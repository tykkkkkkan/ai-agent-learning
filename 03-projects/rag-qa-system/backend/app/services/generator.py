"""生成：检索到的 chunks + System Prompt → DeepSeek → 结构化答案（JSON）。

输出 dict: {"found": bool, "answer": str, "citations": [int], "sources": [...], "citation_fixed": bool}
sources = citations 映射回 chunk 元数据（index / chunk_id / school / year / doc_type / snippet）
"""
import json
import re

import requests
import yaml

from app.prompts import SYSTEM_PROMPT, arrange, build_user_prompt
from app.services.citation import validate

CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"
MODEL = "deepseek-flash"


def _cfg():
    c = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    return c["api_key"], c["base_url"]


def _parse(text: str):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def _ask(key: str, base: str, messages: list[dict], temperature: float) -> str:
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": MODEL, "temperature": temperature, "max_tokens": 1500,
                            "messages": messages})
    r.raise_for_status()
    return (r.json()["choices"][0]["message"].get("content") or "").strip()


def generate(question: str, chunks: list[dict], temperature: float = 0.1, use_litm: bool = True) -> dict:
    """question + top5 chunks → LLM → {"found","answer","citations"}"""
    key, base = _cfg()
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": build_user_prompt(question, chunks, use_litm=use_litm)},
    ]
    content = _ask(key, base, messages, temperature)
    out = _parse(content)
    if not content or not out:
        # 模型偶尔回空内容 / 半截 JSON（验收时踩到过一次 found=null 且 answer 空）：再要一次
        content = _ask(key, base, messages, temperature) or content
        out = _parse(content) or out
    if not out:
        return {"found": None, "answer": content, "citations": [], "raw": True}
    out.setdefault("found", None)
    out.setdefault("answer", "")
    out.setdefault("citations", [])

    ordered = arrange(chunks) if use_litm else list(chunks)
    v = validate(out.get("answer", ""), out.get("citations"), ordered)
    out["citations"] = v["citations"]
    out["sources"] = v["sources"]
    out["citation_fixed"] = v["fixed"]
    return out
