"""主链路：反问、列候选、改写、生成（检索和 LLM 全用假的，测逻辑不测模型）。"""
import app.services.pipeline as P

DIR_CHUNKS = [
    {"chunk_id": "d_001", "school": "复旦大学", "year": "2025", "doc_type": "专业目录",
     "content": "院校: 复旦大学 ; 院系: 计算机科学技术学院 ; 专业代码: 085400 ; 专业名称: 电子信息 ; 学位类别: 专硕 ; 招生人数: 305"},
    {"chunk_id": "d_002", "school": "复旦大学", "year": "2025", "doc_type": "专业目录",
     "content": "院校: 复旦大学 ; 院系: 计算机科学技术学院 ; 专业代码: 081200 ; 专业名称: 计算机科学与技术 ; 学位类别: 学硕 ; 招生人数: 66"},
]


def test_拆专业目录chunk():
    f = P.parse_major_chunk(DIR_CHUNKS[0]["content"])
    assert f == {"school": "复旦大学", "college": "计算机科学技术学院", "code": "085400",
                 "major": "电子信息", "degree": "专硕"}
    assert P.parse_major_chunk("随便一段正文") is None


def test_缺学校先反问不检索(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("缺学校时不该去检索")

    monkeypatch.setattr(P, "retrieve_multi", boom)
    r = P.answer("2025 年计算机专硕复试线是多少？")
    assert r["clarify"] == "school" and r["found"] is None and "哪所学校" in r["answer"]
    assert r["slots"]["school"] == "未指定"


def test_命中多个专业先列候选(monkeypatch):
    monkeypatch.setattr(P, "hybrid_search", lambda q, k=40, flt=None: DIR_CHUNKS)
    monkeypatch.setattr(P, "retrieve_multi", lambda *a, **k: (_ for _ in ()).throw(AssertionError("该先列候选")))
    r = P.answer("复旦大学 2025 年计算机招生人数是多少？")
    assert r["clarify"] == "major" and r["found"] is None
    codes = sorted(c["code"] for c in r["candidates"])
    assert codes == ["081200", "085400"]
    assert "计算机科学技术学院" in r["answer"] and "085400" in r["answer"]


def test_指定了专硕就不列候选直接答(monkeypatch):
    monkeypatch.setattr(P, "hybrid_search", lambda q, k=40, flt=None: DIR_CHUNKS)
    monkeypatch.setattr(P, "multi_query", lambda q, n=3: ["复旦大学 2025 年 0854 电子信息 复试线"])
    seen = {}

    def fake_multi(query, rewrites=None, top=8, **k):
        seen["q"] = query
        seen["rws"] = rewrites
        return [{"chunk_id": "a_1", "content": "x", "school": "复旦大学", "year": "2025", "doc_type": "分数线"}]

    monkeypatch.setattr(P, "retrieve_multi", fake_multi)
    monkeypatch.setattr(P, "generate", lambda q, hits: {"found": True, "answer": "300 分 [1]",
                                                       "citations": [1], "sources": [{"index": 1}]})
    r = P.answer("复旦大学 2025 年计算机专硕复试线是多少？")
    assert r["found"] is True and r["answer"] == "300 分 [1]"
    assert seen["rws"] == ["复旦大学 2025 年 0854 电子信息 复试线"]
    assert r["slots"]["school"] == "复旦大学" and r["slots"]["major"] == "计算机（专硕）"


def test_缺年份时检索问题里补上最近一年(monkeypatch):
    monkeypatch.setattr(P, "hybrid_search", lambda q, k=40, flt=None: []
                        if "专业目录" in (q or "") else [])
    monkeypatch.setattr(P, "multi_query", lambda q, n=3: [])
    seen = {}
    monkeypatch.setattr(P, "retrieve_multi", lambda q, r=None, top=8, **k: seen.setdefault("q", q) and [] or [])
    monkeypatch.setattr(P, "generate", lambda q, hits: {"found": False, "answer": P.REFUSE, "citations": []})
    r = P.answer("复旦计算机专硕复试线是多少？")
    # 默认年份取「复旦最近有分数线的年份」，别写死（补了 2026 的数据后最近一年是 2026）
    from app.services import slots as S
    latest = (S._meta()["schools"]["复旦大学"]["line_years"] or [""])[0]
    assert latest and seen["q"].startswith(f"{latest} 年 ")
    assert r["slots"]["year_defaulted"] is True
