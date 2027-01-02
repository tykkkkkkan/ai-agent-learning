"""把含 rowspan / colspan 的 HTML 表重新解析入库（parser 现在会先把合并格展开成矩形）。

判据：data/raw 下 html 含 rowspan|colspan，且 data/chunks 里有它（= 已入库）。
用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/reingest_cells.py
"""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pymilvus import MilvusClient  # noqa: E402
from ingest_new import ingest_one  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa"
RAW = os.path.join(ROOT, "data", "raw")
CH = os.path.join(ROOT, "data", "chunks")


def main():
    targets = []
    for p in glob.glob(os.path.join(RAW, "*", "*.ht*")):
        h = open(p, encoding="utf-8", errors="ignore").read()
        if not re.search(r"(rowspan|colspan)", h, re.I):
            continue
        school = os.path.basename(os.path.dirname(p))
        fn = os.path.basename(p)
        if os.path.exists(os.path.join(CH, school, fn + ".json")):
            targets.append((school, p))
    print("待重入库", len(targets), flush=True)

    client = MilvusClient(uri="http://localhost:19530")
    n = 0
    for school, p in targets:
        try:
            r = ingest_one(client, school, p)
            n += r.get("rows", 0)
            if r.get("rows"):
                print(r["file"][:52], r["rows"], flush=True)
        except Exception as e:
            print("FAIL", os.path.basename(p)[:40], str(e)[:70], flush=True)
    print("总入库行数", n)


if __name__ == "__main__":
    main()
