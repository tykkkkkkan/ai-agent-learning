"""把所有 data/raw 文件解析成 blocks，写到 data/parsed/<学校>/<文件>.json。

输出：data/parsed/**/*.json  +  data/parse_stats.json（每次运行覆盖）
"""
import json
import os
import time
import traceback

import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.parser import parse_any  # noqa: E402

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
OUT = r"D:/01-项目/rag-knowledge-qa/data/parsed"
STATS = r"D:/01-项目/rag-knowledge-qa/data/parse_stats.json"


def main():
    stats = {"files": 0, "ok": 0, "error": 0, "empty": 0, "blocks": 0, "tables": 0, "texts": 0,
             "errors": [], "empty_files": []}
    t0 = time.time()
    for school in sorted(os.listdir(RAW)):
        sp = os.path.join(RAW, school)
        if not os.path.isdir(sp):
            continue
        od = os.path.join(OUT, school)
        os.makedirs(od, exist_ok=True)
        for fn in os.listdir(sp):
            fp = os.path.join(sp, fn)
            if not os.path.isfile(fp):
                continue
            stats["files"] += 1
            try:
                blocks = parse_any(fp)
            except Exception as e:
                stats["error"] += 1
                stats["errors"].append([school, fn, str(e)[:120]])
                continue
            if not blocks:
                stats["empty"] += 1
                stats["empty_files"].append([school, fn])
                continue
            # 空壳：正文很少
            chars = sum(len(b.text) + sum(len(c) for r in b.rows for c in r) for b in blocks)
            if chars < 200:
                stats["empty"] += 1
                stats["empty_files"].append([school, fn])
            stats["ok"] += 1
            stats["blocks"] += len(blocks)
            stats["tables"] += sum(1 for b in blocks if b.kind == "table")
            stats["texts"] += sum(1 for b in blocks if b.kind == "text")
            with open(os.path.join(od, fn + ".json"), "w", encoding="utf-8") as f:
                json.dump([b.to_dict() for b in blocks], f, ensure_ascii=False)
    stats["seconds"] = round(time.time() - t0, 1)
    json.dump(stats, open(STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print({k: v for k, v in stats.items() if k not in ("errors", "empty_files")})


if __name__ == "__main__":
    main()
