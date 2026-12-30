"""批量生成评测：in-scope 30 题（答对/引用/幻觉，用 LLM 当裁判）+ 10 道拒答题。

指标：
  found_true   模型说找到了（found=true）的比例（30 题）
  correct      LLM 裁判判「答案和标准资料一致」的比例
  hallucinated LLM 裁判判「答案里有标准资料没有的内容」的比例
  citation_ok  citations 里有编号指向 gold 同文档
  refused      10 道「库里没有」的题，模型 found=false 的比例

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/eval_generate.py
"""
import json
import os
import random
import re
import sys
import time

import requests
import yaml
from pymilvus import MilvusClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.prompts import arrange  # noqa: E402
from app.services.generator import generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSET = os.path.join(ROOT, "data/eval/testset_100.json")
REFUSE = os.path.join(ROOT, "data/eval/testset_refuse.json")
OUT = os.path.join(ROOT, "data/eval/gen_eval_small.json")
CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"
TOP = 8

JUDGE = """你是评分员。下面是【问题】、【资料】（模型当时拿到的全部资料）、【模型回答】。
判断两点：
1. 模型回答是否正确回答了问题（结论和资料一致）→ correct
2. 模型回答里有没有【资料】里没有的内容（编造）→ hallucinated
只输出 JSON：{{"correct": true/false, "hallucinated": true/false, "reason": "不超过 20 字"}}

【问题】{q}
【资料】{g}
【模型回答】{a}"""


def _cfg():
    c = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    return c["api_key"], c["base_url"]


def judge(q, gold_content, answer_text):
    key, base = _cfg()
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0, "max_tokens": 1500,
                            "messages": [{"role": "user", "content": JUDGE.format(
                                q=q, g=gold_content[:6000], a=answer_text[:1500])}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"] or ""
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return {"correct": None, "hallucinated": None, "reason": "parse fail"}
    try:
        return json.loads(m.group(0))
    except Exception:
        return {"correct": None, "hallucinated": None, "reason": "json fail"}


def main():
    mc = MilvusClient(uri="http://localhost:19530")
    items = json.load(open(TESTSET, encoding="utf-8"))
    random.seed(20261231)
    sample = random.sample(items, 30)
    refuse = json.load(open(REFUSE, encoding="utf-8"))

    t0 = time.time()
    rows = []
    for it in sample:
        q, gold = it["question"], it["gold_chunk_id"]
        hits = retrieve(q, top=TOP)
        ordered = arrange(hits)
        g = generate(q, hits)

        ctx_text = chr(10).join(f"[{i}] {c['content']}" for i, c in enumerate(ordered, 1))
        jd = judge(q, ctx_text, g.get("answer", ""))

        cited_doc_ok = False
        for c in (g.get("citations") or []):
            if isinstance(c, int) and 1 <= c <= len(ordered):
                if ordered[c - 1]["chunk_id"].split("_")[0] == gold.split("_")[0]:
                    cited_doc_ok = True
                    break

        rows.append({"id": it["id"], "q": q, "found": g.get("found"), "answer": g.get("answer"),
                     "citations": g.get("citations"), "cited_doc_ok": cited_doc_ok, **jd})
        print(f"{it['id']} found={g.get('found')} correct={jd.get('correct')} "
              f"hall={jd.get('hallucinated')} cite_ok={cited_doc_ok} | {q[:30]}", flush=True)

    ref_rows = []
    for it in refuse:
        hits = retrieve(it["question"], top=TOP)
        g = generate(it["question"], hits)
        ref_rows.append({"id": it["id"], "q": it["question"], "found": g.get("found"),
                         "answer": g.get("answer")})
        print(f"{it['id']} refused={not bool(g.get('found'))} | {it['question'][:36]}", flush=True)

    n = len(rows)
    nref = len(ref_rows)
    stat = {
        "in_scope_n": n,
        "found_true": sum(1 for r in rows if r.get("found")) / n,
        "correct": sum(1 for r in rows if r.get("correct")) / n,
        "hallucinated": sum(1 for r in rows if r.get("hallucinated")) / n,
        "citation_ok": sum(1 for r in rows if r.get("cited_doc_ok")) / n,
        "refuse_n": nref,
        "refused": sum(1 for r in ref_rows if not r.get("found")) / nref,
    }
    print("\n=== 汇总 ===")
    print(json.dumps(stat, ensure_ascii=False, indent=1))
    print("耗时", round(time.time() - t0, 1), "s")

    json.dump({"stat": stat, "rows": rows, "refuse": ref_rows},
              open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT)


if __name__ == "__main__":
    main()
