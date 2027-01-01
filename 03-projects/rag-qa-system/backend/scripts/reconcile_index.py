"""对账：Milvus 里多出来的行删掉，缺的行补不回来就报出来。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/reconcile_index.py [--fix]
"""
import argparse
import glob
import json
import os

from pymilvus import MilvusClient

CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fix", action="store_true")
    args = ap.parse_args()

    local = set()
    for p in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(p, encoding="utf-8")):
            local.add(c["chunk_id"])

    client = MilvusClient(uri="http://localhost:19530")
    it = client.query_iterator("rag_chunks_v2", batch_size=5000,
                               filter="", output_fields=["chunk_id"])
    remote, extra = set(), []
    while True:
        batch = it.next()
        if not batch:
            break
        for r in batch:
            cid = r["chunk_id"]
            remote.add(cid)
            if cid not in local:
                extra.append(cid)
    it.close()

    print(f"本地 {len(local)} ｜ 库里 {len(remote)} ｜ 库里多 {len(extra)} ｜ 库里缺 {len(local - remote)}")
    if args.fix and extra:
        for i in range(0, len(extra), 500):
            part = extra[i:i + 500]
            ids = ",".join(f'"{x}"' for x in part)
            client.delete("rag_chunks_v2", filter=f"chunk_id in [{ids}]")
        client.flush("rag_chunks_v2")
        print("已删多余行", len(extra))


if __name__ == "__main__":
    main()
