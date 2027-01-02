"""把「被 parse_html 兜底压平」的文档重新解析一遍（表格块以前被 get_text 覆盖掉了）。

判据：data/parsed 里块数 <3、而 raw 的 html 里有 <table>。
用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/reparse_flat.py [--dry-run]
"""
import argparse
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pymilvus import MilvusClient  # noqa: E402
from ingest_new import ingest_one  # noqa: E402

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
PARSED = r"D:/01-项目/rag-knowledge-qa/data/parsed"
MILVUS_URI = "http://localhost:19530"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    targets = []
    for p in glob.glob(os.path.join(PARSED, "*", "*.json")):
        try:
            bs = json.load(open(p, encoding="utf-8"))
        except Exception:
            continue
        if 0 < len(bs) < 3:
            school = os.path.basename(os.path.dirname(p))
            fn = os.path.basename(p)[:-5]
            raw = os.path.join(RAW, school, fn)
            if os.path.exists(raw) and fn.lower().endswith((".html", ".htm")):
                h = open(raw, encoding="utf-8", errors="ignore").read()
                if "<table" in h.lower():
                    targets.append((school, raw))
    print("待重解析", len(targets), flush=True)

    client = None if args.dry_run else MilvusClient(uri=MILVUS_URI)
    for school, raw in targets:
        try:
            r = ingest_one(client, school, raw, dry_run=args.dry_run)
            print(json.dumps(r, ensure_ascii=False), flush=True)
        except Exception as e:
            print("FAIL", school, os.path.basename(raw), str(e)[:100], flush=True)


if __name__ == "__main__":
    main()
