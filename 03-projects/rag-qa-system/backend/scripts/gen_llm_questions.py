"""给 100 题测试集补「其他学校」的题：让 DeepSeek 读 chunk 出题。

- 输入：data/chunks 里非复旦、kind=text、长度 120~320 的 chunk（每校最多 2 条）
- 输出：data/eval/llm_generated.json，字段 {id, question, answer, gold_chunk_id, gold_school, gold_year, gold_doc_type, source}
- key 运行时从 Hermes config 读（不打印、不落盘）

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/gen_llm_questions.py --n 60
"""
import argparse
import collections
import concurrent.futures
import glob
import json
import os
import random
import re

import requests
import yaml

ROOT = r"D:/01-项目/rag-knowledge-qa"
CHUNKS = os.path.join(ROOT, "data/chunks")
OUT = os.path.join(ROOT, "data/eval/llm_generated.json")
CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"

PROMPT = """你是考研考生。下面是一段从学校官网扒下来的招生信息原文（可能有排版噪声）。
请根据这段文字出 1 个考生会问的问题：
1. 问题必须能用这段文字直接回答（答案就在原文里）；
2. 问题里不要出现「这段文字」「原文」「根据上文」这类词；
3. 尽量带上学校名和年份，像真实提问；问题 15~30 字、口语化；
4. 同时给出答案（从原文摘，别改写）。
只输出 JSON：{{"question": "...", "answer": "..."}}

学校：{school}
年份：{year}
类型：{doc_type}
原文：
{content}"""


def pick_chunks(n, skip=(), seed=20261231):
    pool = []
    for f in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(f, encoding="utf-8")):
            if c["school"] == "复旦大学" or c["kind"] != "text":
                continue
            t = c["content"]
            if not (120 <= len(t) <= 320):
                continue
            if sum(ch.isascii() and ch.isalpha() for ch in t) > len(t) * 0.3:
                continue
            if "欢迎访问" in t or "列1" in t:
                continue
            if not any(k in t for k in ("复试", "录取", "报考", "招生", "考试", "学费", "学制", "调剂", "分数线", "推免", "奖助")):
                continue
            if c["chunk_id"] in skip:
                continue
            pool.append(c)

    random.seed(seed)
    by = collections.defaultdict(list)
    for c in pool:
        by[c["school"]].append(c)
    schools = list(by)
    random.shuffle(schools)
    picked, per = [], collections.Counter()
    for s in schools:
        cands = by[s][:]
        random.shuffle(cands)
        for c in cands:
            if per[s] >= 2:
                break
            picked.append(c)
            per[s] += 1
            if len(picked) >= n:
                return picked
    return picked


def ask(key, base, c):
    body = PROMPT.format(school=c["school"], year=c["year"], doc_type=c["doc_type"],
                         content=c["content"][:400])
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0.3,
                            "messages": [{"role": "user", "content": body}], "max_tokens": 1200})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    ap.add_argument("--seed", type=int, default=20261231)
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--skip", default="")
    args = ap.parse_args()

    cfg = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    key, base = cfg["api_key"], cfg["base_url"]

    skip = set()
    if args.skip and os.path.exists(args.skip):
        skip = {x["gold_chunk_id"] for x in json.load(open(args.skip, encoding="utf-8"))}
    chunks = pick_chunks(args.n, skip, args.seed)
    print("选了", len(chunks), "条 chunk，来自", len({c["school"] for c in chunks}), "所学校")

    out = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(ask, key, base, c): c for c in chunks}
        for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            c = futs[fut]
            try:
                q = fut.result()
            except Exception as e:
                print("ERR", c["chunk_id"], e)
                continue
            if not q or not q.get("question"):
                print("BAD", c["chunk_id"])
                continue
            out.append({
                "id": f"T{i:02d}",
                "question": q["question"].strip(),
                "answer": q.get("answer", "").strip()[:120],
                "gold_chunk_id": c["chunk_id"],
                "gold_school": c["school"],
                "gold_year": c["year"],
                "gold_doc_type": c["doc_type"],
                "source": "llm-文",
            })
            print(i, "ok", c["school"], "|", q["question"][:40], flush=True)

    json.dump(out, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", args.out, len(out), "题")


if __name__ == "__main__":
    main()
