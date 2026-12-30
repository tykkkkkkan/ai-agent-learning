"""造「口语测试集」：把 100 题里的 30 道问句改写成考生口语版 → data/eval/testset_oral.json

- 目的：100 题的问法本来就规整，测不出「查询改写」的收益；要测它得用口语/简称的问法
- 改写要求：用常见简称、口语化、短一些，但学校/年份/专业等关键信息保留（可用简称）
- 用 DeepSeek（key 从 Hermes config 读，不打印）

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/build_oral_testset.py
"""
import concurrent.futures
import json
import os
import random
import re

import requests
import yaml

ROOT = r"D:/01-项目/rag-knowledge-qa"
SRC = os.path.join(ROOT, "data/eval/testset_100.json")
OUT = os.path.join(ROOT, "data/eval/testset_oral.json")
CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"

PROMPT = """把下面这个考研咨询问题，改写成考生在微信里随手打出来的口语问法：
- 用常见简称（复旦大学→复旦、华中科技大学→华科、哈尔滨工业大学→哈工大、中国传媒大学→中传、对外经济贸易大学→贸大）
- 句子短一点、口语一点（"……多少分呀"这种语气）
- 但学校、年份、专业这些能定位答案的关键信息必须保留（可以缩写，但不能删）
- 不要编造原问题里没有的信息
只输出 JSON：{{"question": "..."}}

原问题：{q}"""


def ask(key, base, q):
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0.4, "max_tokens": 1200,
                            "messages": [{"role": "user", "content": PROMPT.format(q=q)}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"]
    m = re.search(r"\{.*\}", txt, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0)).get("question")
    except Exception:
        return None


def main():
    cfg = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    key, base = cfg["api_key"], cfg["base_url"]

    items = json.load(open(SRC, encoding="utf-8"))
    random.seed(20261231)
    picked = random.sample(items, 30)

    out = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        futs = {ex.submit(ask, key, base, x["question"]): x for x in picked}
        for i, fut in enumerate(concurrent.futures.as_completed(futs), 1):
            x = futs[fut]
            try:
                oq = fut.result()
            except Exception as e:
                print("ERR", e)
                continue
            if not oq:
                continue
            out.append({
                "id": f"O{i:02d}", "question": oq.strip(),
                "original": x["question"],
                "gold_chunk_id": x["gold_chunk_id"], "gold_school": x["gold_school"],
                "gold_year": x["gold_year"], "gold_doc_type": x["gold_doc_type"],
                "source": "oral-改写",
            })
            print(i, "|", oq[:50], "<-", x["question"][:30], flush=True)

    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT, len(out))


if __name__ == "__main__":
    main()
