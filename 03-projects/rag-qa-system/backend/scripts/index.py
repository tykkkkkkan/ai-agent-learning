"""建索引：把 data/chunks 的 chunk 用 BGE-M3 变向量，写进 Milvus（rag_chunks）。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/index.py --limit 200   # 小跑
    PYTHONPATH= ... index.py --recreate   # 重建 collection 并全量写入
"""
import argparse
import glob
import json
import os
import sys
import time

from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.indexer import (  # noqa: E402
    COLLECTION, EMBED_MODEL_PATH, chunk_to_row, recreate_collection,
)

MILVUS_URI = "http://localhost:19530"
CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
BATCH = 256


def load_chunks(limit: int = 0):
    out = []
    for f in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(f, encoding="utf-8")):
            out.append(c)
            if limit and len(out) >= limit:
                return out
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（小样验证）")
    ap.add_argument("--recreate", action="store_true", help="重建 collection")
    args = ap.parse_args()

    client = MilvusClient(uri=MILVUS_URI)
    if args.recreate or not client.has_collection(COLLECTION):
        recreate_collection(client)
        print("collection 已重建:", COLLECTION)

    chunks = load_chunks(args.limit)
    print("待向量化:", len(chunks))

    model = SentenceTransformer(EMBED_MODEL_PATH, device="cuda")
    t0 = time.time()
    for i in range(0, len(chunks), BATCH):
        part = chunks[i:i + BATCH]
        vecs = model.encode([c["content"] for c in part], batch_size=64,
                            normalize_embeddings=True, show_progress_bar=False)
        rows = [chunk_to_row(c, v.tolist()) for c, v in zip(part, vecs)]
        client.insert(collection_name=COLLECTION, data=rows)
        print(f"{i + len(part)}/{len(chunks)}  {round(time.time() - t0, 1)}s")

    print("完成, collection 行数:", client.get_collection_stats(collection_name=COLLECTION))


if __name__ == "__main__":
    main()
