"""引用校验 + sources 字段（PRD F-04 出处区要的东西）。"""
from app.services.citation import build_sources, extract_markers, validate

CHUNKS = [
    {"chunk_id": "a_001", "school": "复旦大学", "year": "2025", "doc_type": "分数线",
     "title_path": "初试成绩基本要求", "page": 2, "doc_id": "", "content": "代码及名称: 0854 电子信息 ; 总分: 300"},
    {"chunk_id": "a_002", "school": "复旦大学", "year": "2025", "doc_type": "专业目录",
     "title_path": "", "page": 1, "doc_id": "", "content": "专业代码: 085400 ; 专业名称: 电子信息"},
]


def test_抽引用编号():
    assert extract_markers("结论一 [1]，结论二 [2][1]。") == [1, 2, 1]
    assert extract_markers("没有引用的句子") == []


def test_越界编号被丢掉():
    v = validate("根据资料 [1][9]。", [1, 9], CHUNKS)
    assert v["citations"] == [1]
    assert v["fixed"] is True


def test_answer里的编号自动并进citations():
    v = validate("只有句子里有编号 [2]。", [1], CHUNKS)
    assert v["citations"] == [1, 2] and v["fixed"] is True


def test_sources带文档名和位置():
    s = build_sources([1], CHUNKS)[0]
    assert s["index"] == 1 and s["school"] == "复旦大学" and s["year"] == "2025"
    assert s["page"] == 2 and s["title_path"] == "初试成绩基本要求"
    assert "0854 电子信息" in s["snippet"]
    assert "doc_name" in s


def test_没改就不算fixed():
    v = validate("结论 [1]。", [1], CHUNKS)
    assert v["citations"] == [1] and v["fixed"] is False
