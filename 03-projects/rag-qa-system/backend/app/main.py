"""FastAPI 入口：检索问答接口。

POST /api/ask  {"question": "…（≤200 字）", "history": [{"q": "…", "answer": "…"}], "top": 8}
→ {"found": bool|null, "answer": "…", "citations": [2,5], "sources": [...],
   "slots": {"year": "2025", "school": "复旦大学", "major": "计算机（专硕）", "year_defaulted": false},
   "standalone": "（指代消解后的完整问题）", "question": "…",
   "clarify": "school|major" 或 省略, "candidates": [...] 或 省略}

found=null 表示没直接答而是反问 / 列候选（看 clarify 和 candidates）。
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.services.pipeline import answer as answer_question

MAX_Q = 200

app = FastAPI(title="考研院校招生信息问答", version="0.3.0")


class Turn(BaseModel):
    q: str
    answer: str = ""


class AskRequest(BaseModel):
    question: str = Field("", max_length=1000)   # 真正的长度校验在下面，为了给中文提示
    history: list[Turn] = []
    top: int = Field(8, ge=1, le=20)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/api/ask")
def ask(req: AskRequest) -> dict:
    q = req.question.strip()
    if not q:
        raise HTTPException(status_code=422, detail="问题不能为空")
    if len(q) > MAX_Q:
        raise HTTPException(status_code=422, detail=f"最多 {MAX_Q} 字")
    hist = [{"q": t.q, "answer": t.answer} for t in req.history][-3:]
    return answer_question(q, history=hist, top=req.top)
