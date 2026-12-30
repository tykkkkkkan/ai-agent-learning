"""幻觉检测：逐句 NLI 核验（IDEA-CCNL/Erlangshen-Roberta-110M-NLI，中文）。

流程：
  答案按句拆开 → 每句找它标了哪些 [n]（没标就用全部资料）→ premise=引用的资料, hypothesis=该句
  → NLI 判 ENTAILMENT（支持）/ NEUTRAL（无关）/ CONTRADICTION（矛盾）
  → 非 ENTAILMENT 的句子标成「无依据」。不调 LLM，本地小模型，快。

用法：
    from app.services.hallucination import check
    r = check(answer, ordered_chunks)   # ordered_chunks 是 prompt 里 [1..n] 那个顺序
"""
import os
import re

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

MODEL_PATH = r"D:/01-项目/rag-knowledge-qa/data/models/erlangshen-nli"
LABELS = {0: "CONTRADICTION", 1: "NEUTRAL", 2: "ENTAILMENT"}

_tok = None
_model = None


def _load():
    global _tok, _model
    if _model is None:
        _tok = AutoTokenizer.from_pretrained(MODEL_PATH)
        _model = AutoModelForSequenceClassification.from_pretrained(MODEL_PATH)
        _model.eval()
    return _tok, _model


def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[。！？!?])\s*|\n", text or "")
    return [p.strip() for p in parts if p.strip() and re.search(r"[\u4e00-\u9fff]", p)]


def _nli(premise: str, hypothesis: str) -> tuple[str, float]:
    tok, model = _load()
    x = tok(premise[:1500], hypothesis[:300], return_tensors="pt", truncation=True, max_length=512)
    with torch.no_grad():
        logits = model(**x).logits
    pr = torch.softmax(logits, -1)[0]
    idx = int(pr.argmax())
    return LABELS[idx], float(pr[idx])


def check(answer: str, ordered_chunks: list[dict]) -> dict:
    """逐句核验；返回 {"sentences":[{sentence,cites,label,score,supported}], "supported": n, "total": n}"""
    sents = split_sentences(answer)
    rows = []
    for s in sents:
        cites = [int(x) for x in re.findall(r"\[(\d+)\]", s)]
        cites = [c for c in cites if 1 <= c <= len(ordered_chunks)]
        premise = " ".join(ordered_chunks[c - 1].get("content", "") for c in cites) if cites \
            else " ".join(c.get("content", "") for c in ordered_chunks)
        hyp = re.sub(r"\[\d+\]", "", s).strip()
        label, score = _nli(premise, hyp)
        rows.append({"sentence": s, "cites": cites, "label": label, "score": round(score, 3),
                     "supported": label == "ENTAILMENT"})
    n_ok = sum(1 for r in rows if r["supported"])
    return {"sentences": rows, "supported": n_ok, "total": len(rows)}
