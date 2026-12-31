"""FastAPI 入口：检索问答接口。

POST /api/ask  {"question": "...", "history": [{"q": "...", "answer": "..."}], "top": 8}
→ {"found": bool, "answer": "...", "citations": [2,5], "sources": [...],
   "standalone": "（指代消解后的完整问题）", "question": "..."}
"""
from fastapi import FastAPI
from pydantic import BaseModel

from app.services.dialogue import rewrite_with_history
from app.services.generator import generate
from app.services.retriever import retrieve

app = FastAPI(title="考研院校招生信息问答", version="0.2.0")


class Turn(BaseModel):
    q: str
    answer: str = ""


class AskRequest(BaseModel):
    question: str
    history: list[Turn] = []
    top: int = 8


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/ask")
def ask(req: AskRequest) -> dict:
    hist = [{"q": t.q, "answer": t.answer} for t in req.history][-3:]
    standalone = rewrite_with_history(hist, req.question) if hist else req.question
    hits = retrieve(standalone, top=req.top)
    out = generate(standalone, hits)
    out["standalone"] = standalone
    out["question"] = req.question
    return out
