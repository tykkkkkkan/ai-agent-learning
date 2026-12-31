"""把 data/chunks 里的 page 字段同步到 rag_chunks_v2 —— 只改 page，不重算向量。

背景：chunker 以前给文本 chunk 写 page=None（只有表格 chunk 有页码），出处区就没页码。
现在 chunker 改成记「这段文字从哪一页开始」，chunk_id / content 都没变，
所以把行从库里读出来、改掉 page 再 upsert 回去（向量原样带回，不占 GPU）。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/patch_page.py [--dry-run]
"""
import argparse
import glob
import json
import os
import sys

from pymilvus import MilvusClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.indexer import COLLECTION_V2  # noqa: E402

MILVUS_URI = "http://localhost:19530"
CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
FIELDS = ["chunk_id", "dense_vector", "content", "school", "year", "doc_type",
          "title_path", "kind", "page", "doc_id"]
BATCH = 512


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    want = {}
    for p in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(p, encoding="utf-8")):
            want[c["chunk_id"]] = int(c.get("page") or 0)
    print("本地 chunk 数:", len(want))

    client = MilvusClient(uri=MILVUS_URI)
    it = client.query_iterator(collection_name=COLLECTION_V2, batch_size=2000,
                               filter="", output_fields=FIELDS)
    changed, total, buf = 0, 0, []
    while True:
        batch = it.next()
        if not batch:
            break
        for row in batch:
            total += 1
            target = want.get(row["chunk_id"], int(row.get("page") or 0))
            if int(row.get("page") or 0) != target:
                row["page"] = target
                changed += 1
                buf.append(row)
                if len(buf) >= BATCH:
                    if not args.dry_run:
                        client.upsert(collection_name=COLLECTION_V2, data=buf)
                    buf = []
    it.close()
    if buf and not args.dry_run:
        client.upsert(collection_name=COLLECTION_V2, data=buf)
    print(f"扫了 {total} 行，page 要改 {changed} 行" + ("（dry-run 没写）" if args.dry_run else ""))
    if not args.dry_run:
        client.flush(COLLECTION_V2)
        print("已 flush")


if __name__ == "__main__":
    main()
