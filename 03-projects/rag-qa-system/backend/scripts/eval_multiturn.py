"""多轮对话评测：10 组「第一轮问分数线 → 第二轮问招生人数（那它的招生人数呢）」。

两组对照：
  A 无历史：直接把「那它的招生人数呢？」当独立问题 → 检索/生成（应该答不准）
  B 有历史：Dialogue（指代消解改写成完整问题）→ 检索/生成

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_multiturn.py
"""
import glob
import json
import os
import re
import sys
import time

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.dialogue import Dialogue  # noqa: E402
from app.services.generator import _cfg, generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
OUT = os.path.join(ROOT, "data/eval/eval_multiturn.json")
TOP = 8

JUDGE = """你是评分员。下面是【问题】、【标准资料】、【模型回答】。
判断模型回答是否正确回答了问题（结论与标准资料一致就行，措辞不限）。
只输出 JSON：{{"correct": true/false, "reason": "不超过 20 字"}}

【问题】{q}
【标准资料】{g}
【模型回答】{a}"""


def judge(q, gold, ans):
    key, base = _cfg()
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0, "max_tokens": 800,
                            "messages": [{"role": "user", "content": JUDGE.format(
                                q=q, g=gold[:800], a=ans[:500])}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def build_pairs():
    """复旦 2025：分数线 chunk（代码及名称）↔ 专业目录 chunk（同代码+名，有招生人数）"""
    line, major = [], {}
    for f in glob.glob(os.path.join(ROOT, "data/chunks/复旦大学/*.json")):
        for c in json.load(open(f, encoding="utf-8")):
            if c["doc_type"] == "分数线" and "代码及名称" in c["content"]:
                line.append(c)
            if c["doc_type"] == "专业目录" and "招生人数" in c["content"]:
                m = re.search(r"专业代码: (\d+).*?专业名称: ([^;]+)", c["content"])
                if m:
                    major.setdefault((m.group(1)[:4], m.group(2).strip()), c)

    pairs = []
    for c in line:
        m = re.search(r"代码及名称: (.+?) ;", c["content"])
        if not m:
            continue
        nm = m.group(1).strip()
        code, name = nm.split()[0], " ".join(nm.split()[1:])
        mc = major.get((code, name))
        if mc:
            pairs.append({"name": name, "code": code, "line": c, "major": mc})
    return pairs[:10]


def main():
    pairs = build_pairs()
    print("配出", len(pairs), "组")
    rows = []
    t0 = time.time()

    for i, p in enumerate(pairs, 1):
        q1 = f"复旦大学 2025 年 {p['code']} {p['name']} 的复试分数线是多少？"
        q2 = "那它的招生人数呢？"
        gold2 = p["major"]["content"]

        # A：无历史，直接问 q2
        hits = retrieve(q2, top=TOP)
        ga = generate(q2, hits)
        ja = judge(q2, gold2, ga.get("answer", ""))

        # B：有历史（Dialogue）
        d = Dialogue()
        r1 = d.ask(q1)
        r2 = d.ask(q2)
        jb = judge(r2.get("standalone", q2), gold2, r2.get("answer", ""))

        rows.append({"i": i, "q1": q1, "q2": q2, "standalone": r2.get("standalone"),
                     "A_correct": (ja or {}).get("correct"), "B_correct": (jb or {}).get("correct"),
                     "B_answer": r2.get("answer", "")[:150]})
        print(f"{i} A={rows[-1]['A_correct']} B={rows[-1]['B_correct']} | {r2.get('standalone','')[:60]}", flush=True)

    n = len(rows)
    a_ok = sum(1 for r in rows if r["A_correct"])
    b_ok = sum(1 for r in rows if r["B_correct"])
    print(f"\n组数 {n} | 耗时 {time.time() - t0:.1f}s")
    print(f"A 无历史 correct {a_ok / n:.3f} ({a_ok}/{n})")
    print(f"B 有历史 correct {b_ok / n:.3f} ({b_ok}/{n})")
    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
