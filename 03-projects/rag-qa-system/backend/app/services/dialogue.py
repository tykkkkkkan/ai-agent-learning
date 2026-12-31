"""多轮对话：对话历史管理 + 指代消解。

难点：用户第二轮常说「那它呢」「那招生人数呢」——省略了对象，直接拿去检索会搜错。
做法：把「历史 + 本轮问题」交给 DeepSeek 改写成一句能独立看懂的问题，再走主链路。

用法：
    d = Dialogue()
    r1 = d.ask("复旦大学 2025 年 0854 电子信息的复试分数线是多少？")
    r2 = d.ask("那它的招生人数呢？")   # → standalone: "复旦大学 2025 年 085400 电子信息（专硕）的招生人数是多少？"
    r2["standalone"] 能看到改写后的句子
"""
import requests
import yaml

CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"

REWRITE_PROMPT = """你是多轮对话的「指代消解」模块。
下面有对话历史。用户最后一句可能省略了指代对象（它/这个/那/该校等）或省略了主语。
请把它改写成一个能独立看懂的完整问题：
- 补全省略的学校 / 年份 / 专业等信息（从历史里找）
- 不改变意思，不要回答问题
- 只输出改写后的那一句话，不要解释

对话历史：
{history}

本轮用户说：{q}
"""


def _cfg():
    c = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    return c["api_key"], c["base_url"]


def rewrite_with_history(history: list[dict], q: str) -> str:
    """history: [{"q": 用户问题, "answer": 助手回答}]；没有历史就原样返回"""
    if not history:
        return q
    hist = "\n".join(f"用户：{h['q']}\n助手：{(h.get('answer') or '')[:150]}" for h in history)
    key, base = _cfg()
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0.2, "max_tokens": 800,
                            "messages": [{"role": "user", "content": REWRITE_PROMPT.format(history=hist, q=q)}]})
    r.raise_for_status()
    txt = (r.json()["choices"][0]["message"]["content"] or "").strip()
    return txt.splitlines()[-1].strip() if txt else q


class Dialogue:
    """脚本/评测里的多轮会话：自己记历史，每次 ask 走同一条主链路。"""

    def __init__(self, max_turns: int = 3):
        self.history: list[dict] = []
        self.max_turns = max_turns

    def ask(self, q: str) -> dict:
        from app.services.pipeline import answer

        out = answer(q, history=self.history, top=8)
        self.history.append({"q": q, "answer": (out.get("answer") or "")[:200]})
        self.history = self.history[-self.max_turns:]
        return out
