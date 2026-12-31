"""接口层：参数校验（AC-01）+ 返回结构（F-03/F-04）。检索和生成都打桩。"""
import pytest
from fastapi.testclient import TestClient

import app.main as M

client = TestClient(M.app)


def fake_answer(question, history=None, top=8, **k):
    return {
        "found": True,
        "answer": f"答：{question} [1]",
        "citations": [1],
        "sources": [{"index": 1, "school": "复旦大学", "year": "2025", "doc_type": "分数线",
                     "doc_name": "2025_复试分数线_复旦.pdf", "page": 2, "title_path": "",
                     "snippet": "代码及名称: 0854 电子信息 ; 总分: 300"}],
        "slots": {"year": "2025", "school": "复旦大学", "major": "计算机（专硕）", "year_defaulted": False},
        "standalone": question,
        "question": question,
        "_hist": history,
        "_top": top,
    }


def test_health():
    assert client.get("/api/health").json() == {"status": "ok"}


def test_正常提问返回结构(monkeypatch):
    monkeypatch.setattr(M, "answer_question", fake_answer)
    r = client.post("/api/ask", json={"question": "复旦大学 2025 年计算机专硕复试线是多少？"})
    assert r.status_code == 200
    d = r.json()
    assert d["found"] is True and "[1]" in d["answer"]
    assert d["slots"]["school"] == "复旦大学"
    assert d["sources"][0]["doc_name"] and d["sources"][0]["page"] == 2


def test_空问题不接(monkeypatch):
    monkeypatch.setattr(M, "answer_question", fake_answer)
    for q in ("", "   "):
        r = client.post("/api/ask", json={"question": q})
        assert r.status_code == 422 and "不能为空" in r.json()["detail"]


def test_超过200字不接(monkeypatch):
    monkeypatch.setattr(M, "answer_question", fake_answer)
    ok = "复旦" * 100          # 刚好 200 字
    assert client.post("/api/ask", json={"question": ok}).status_code == 200
    r = client.post("/api/ask", json={"question": ok + "啊"})
    assert r.status_code == 422 and r.json()["detail"] == "最多 200 字"


def test_历史只传最近3轮(monkeypatch):
    monkeypatch.setattr(M, "answer_question", fake_answer)
    hist = [{"q": f"q{i}", "answer": "a"} for i in range(5)]
    d = client.post("/api/ask", json={"question": "那学硕呢？", "history": hist}).json()
    assert [h["q"] for h in d["_hist"]] == ["q2", "q3", "q4"]


def test_top参数越界不接(monkeypatch):
    monkeypatch.setattr(M, "answer_question", fake_answer)
    assert client.post("/api/ask", json={"question": "x", "top": 99}).status_code == 422
