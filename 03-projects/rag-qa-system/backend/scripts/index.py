"""建索引：把 data/chunks 的 chunk 用 BGE-M3 变向量，写进 Milvus（rag_chunks）。

显存保守设置（8G 显存的 5060 扛不住大 batch）：
  - encode 批 8、fp16、每批 sleep 1 秒 + empty_cache
  - 按长度排序后再分批，避免长 chunk 把 padding 拉满
  - 断点续跑：默认跳过 collection 里已有的 chunk_id；--recreate 才清空重来
  - --device cpu：彻底不用显卡（慢但绝对不崩）

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/index.py
    ... index.py --recreate    # 重建 collection 全量写
    ... index.py --device cpu  # 纯 CPU 跑
    ... index.py --limit 200   # 小样验证
"""
import argparse
import glob
import json
import os
import sys
import time

import torch
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.indexer import (  # noqa: E402
    COLLECTION, EMBED_MODEL_PATH, chunk_to_row, recreate_collection,
)

MILVUS_URI = "http://localhost:19530"
CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
ENCODE_BATCH = 4      # 一次送进 GPU 的条数（曾经 64 → 8 → 4，8G 显存要省着用）
INSERT_BATCH = 256    # 累计多少条写一次 Milvus
SLEEP_PER_ENCODE = 1.0  # 每算完一小批（4 条）歇几秒，让 GPU 停一停
SLEEP_BETWEEN = 2.0   # 每写一批（256 条）再歇几秒
MAX_SEQ_LEN = 1024    # 防止个别长 chunk 把 padding 拉到 8192


def load_chunks(limit: int = 0):
    out = []
    for f in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(f, encoding="utf-8")):
            out.append(c)
            if limit and len(out) >= limit:
                return out
    return out


def existing_ids(client) -> set:
    """collection 里已写入的 chunk_id"""
    ids = set()
    it = client.query_iterator(collection_name=COLLECTION, batch_size=5000,
                               filter="", output_fields=["chunk_id"])
    while True:
        batch = it.next()
        if not batch:
            break
        ids.update(x["chunk_id"] for x in batch)
    it.close()
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="只跑前 N 条（小样验证）")
    ap.add_argument("--recreate", action="store_true", help="清空 collection 全量重来")
    ap.add_argument("--device", default="cuda", choices=["cuda", "cpu"])
    args = ap.parse_args()

    client = MilvusClient(uri=MILVUS_URI)
    if args.recreate or not client.has_collection(COLLECTION):
        recreate_collection(client)
        print("collection 已重建:", COLLECTION)
        done = set()
    else:
        done = existing_ids(client)
        print("已有", len(done), "条，接着写")

    chunks = load_chunks(args.limit)
    todo = [c for c in chunks if c["chunk_id"] not in done]
    # 按长度排序：长度相近的凑一批，padding 少、显存稳
    todo.sort(key=lambda c: len(c.get("content") or ""))
    print("本次待向量化:", len(todo), "/", len(chunks))
    if not todo:
        print("没有要写的了")
        return

    kw = {"model_kwargs": {"torch_dtype": torch.float16}} if args.device == "cuda" else {}
    model = SentenceTransformer(EMBED_MODEL_PATH, device=args.device, **kw)
    model.max_seq_length = MAX_SEQ_LEN

    t0 = time.time()
    for i in range(0, len(todo), INSERT_BATCH):
        part = todo[i:i + INSERT_BATCH]
        rows = []
        for j in range(0, len(part), ENCODE_BATCH):
            mini = part[j:j + ENCODE_BATCH]
            with torch.no_grad():
                vecs = model.encode([c["content"] for c in mini], batch_size=ENCODE_BATCH,
                                    normalize_embeddings=True, show_progress_bar=False)
            rows.extend(chunk_to_row(c, v.tolist()) for c, v in zip(mini, vecs))
            time.sleep(SLEEP_PER_ENCODE)
        client.upsert(collection_name=COLLECTION, data=rows)
        if args.device == "cuda":
            torch.cuda.empty_cache()
        print(f"{i + len(part)}/{len(todo)}  {round(time.time() - t0, 1)}s", flush=True)
        time.sleep(SLEEP_BETWEEN)

    client.flush(COLLECTION)
    print("完成, collection 行数:", client.query(COLLECTION, filter="",
                                             output_fields=["count(*)"]))
    if args.device == "cuda":
        print("显存峰值 MB:", round(torch.cuda.max_memory_allocated() / 1024 / 1024, 1))


if __name__ == "__main__":
    main()
