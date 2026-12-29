"""对 data/parsed 跑清洗，写 data/cleaned/ + data/clean_stats.json。"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.cleaner import clean_blocks  # noqa: E402

PARSED = r"D:/01-项目/rag-knowledge-qa/data/parsed"
OUT = r"D:/01-项目/rag-knowledge-qa/data/cleaned"
STATS = r"D:/01-项目/rag-knowledge-qa/data/clean_stats.json"


def main():
    tot = {"docs": 0, "in": 0, "out": 0, "drop_text": 0, "drop_table": 0}
    for school in sorted(os.listdir(PARSED)):
        sp = os.path.join(PARSED, school)
        if not os.path.isdir(sp):
            continue
        od = os.path.join(OUT, school)
        os.makedirs(od, exist_ok=True)
        for fn in os.listdir(sp):
            try:
                blocks = json.load(open(os.path.join(sp, fn), encoding="utf-8"))
            except Exception:
                continue
            cleaned, st = clean_blocks(blocks)
            tot["docs"] += 1
            for k in ("in", "out", "drop_text", "drop_table"):
                tot[k] += st[k]
            with open(os.path.join(od, fn), "w", encoding="utf-8") as f:
                json.dump(cleaned, f, ensure_ascii=False)
    json.dump(tot, open(STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(tot)


if __name__ == "__main__":
    main()
