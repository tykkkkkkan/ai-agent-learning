"""改了 cleaner / chunker 之后，只重算受影响的文档（不重跑全量 54,826 条）。

做法：
  1. 拿旧快照（每篇文档的 chunk_id + content 指纹）和现在 data/chunks 比，列表不一样的文档 = 受影响
  2. 受影响文档：先按 doc_id 删掉 rag_chunks_v2 里的旧行（chunk 编号会重排，不能直接 upsert 盖）
  3. 重新 BGE-M3 向量化 → upsert 回去（sparse 字段还是由 Milvus 的 BM25 function 自动填）

续跑：--resume 跳过第 2 步（旧行已经删过），只补「chunk_id 还不在库里」的那些，
      中途被杀掉了也不用从头再来。

显存保守（8G 的 5060 上一 batch 64 崩过整机）：默认 encode 批 8、每批歇 0.5s；
显存够空的时候可以 --encode-batch 16 --sleep-encode 0.1 提速。

用法：
  PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/reindex_changed.py \\
      --old C:/.../chunk_snapshot_old.json [--dry-run] [--resume] \\
      [--encode-batch 16] [--sleep-encode 0.1] [--sleep-insert 0.3] [--insert-batch 512]
"""
import argparse
import glob
import hashlib
import json
import os
import sys
import time

import torch
from pymilvus import MilvusClient
from sentence_transformers import SentenceTransformer

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.indexer import COLLECTION_V2, EMBED_MODEL_PATH, chunk_to_row  # noqa: E402

MILVUS_URI = "http://localhost:19530"
CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
MAX_SEQ_LEN = 1024


def fingerprint(content: str) -> str:
    return hashlib.md5((content or "").encode("utf-8")).hexdigest()[:12]


def scan():
    out = {}
    for p in glob.glob(CHUNKS + "/*/*.json"):
        rel = p.replace(CHUNKS + "\\", "").replace("\\", "/")
        cs = json.load(open(p, encoding="utf-8"))
        out[rel] = [[c["chunk_id"], fingerprint(c.get("content") or "")] for c in cs]
    return out


def doc_id_of(rel: str) -> str:
    """跟 chunk.py 的算法一致：md5("{学校}/{文件名}")[:10]"""
    return hashlib.md5(rel.encode("utf-8")).hexdigest()[:10]


def existing_ids(client) -> set:
    ids = set()
    it = client.query_iterator(collection_name=COLLECTION_V2, batch_size=5000,
                               filter="", output_fields=["chunk_id"])
    while True:
        b = it.next()
        if not b:
            break
        ids.update(x["chunk_id"] for x in b)
    it.close()
    return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True, help="旧快照 json（{文档相对路径: [[chunk_id, 指纹], ...]}）")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--resume", action="store_true", help="旧行已经删过了：跳过 delete，只补缺的 chunk_id")
    ap.add_argument("--encode-batch", type=int, default=8)
    ap.add_argument("--insert-batch", type=int, default=256)
    ap.add_argument("--sleep-encode", type=float, default=0.5)
    ap.add_argument("--sleep-insert", type=float, default=1.0)
    args = ap.parse_args()

    old = json.load(open(args.old, encoding="utf-8"))
    cur = scan()
    changed = [rel for rel in cur if old.get(rel) != cur[rel]]
    gone = [rel for rel in old if rel not in cur]
    print(f"文档 {len(cur)}，受影响 {len(changed)}，消失 {len(gone)}")
    todo_all = []
    for rel in changed:
        todo_all += json.load(open(os.path.join(CHUNKS, rel.replace("/", os.sep)), encoding="utf-8"))
    print("受影响 chunk 数:", len(todo_all))
    if args.dry_run:
        for r in changed[:15]:
            print("  ", r, old.get(r) and len(old[r]) or 0, "->", len(cur[r]))
        return

    client = MilvusClient(uri=MILVUS_URI)
    if args.resume:
        have = existing_ids(client)
        todo = [c for c in todo_all if c["chunk_id"] not in have]
        print(f"续跑：库里已有 {len(have)} 条，本次待向量化 {len(todo)} 条")
    else:
        for rel in changed:
            client.delete(collection_name=COLLECTION_V2, filter=f'doc_id == "{doc_id_of(rel)}"')
        print("旧行已删")
        todo = todo_all
    if not todo:
        print("没有要写的了")
        return

    todo.sort(key=lambda c: len(c.get("content") or ""))
    print(f"参数 encode_batch={args.encode_batch} insert_batch={args.insert_batch} "
          f"sleep_encode={args.sleep_encode} sleep_insert={args.sleep_insert}", flush=True)

    model = SentenceTransformer(EMBED_MODEL_PATH, device="cuda", model_kwargs={"torch_dtype": torch.float16})
    model.max_seq_length = MAX_SEQ_LEN

    t0 = time.time()
    for i in range(0, len(todo), args.insert_batch):
        part = todo[i:i + args.insert_batch]
        rows = []
        for j in range(0, len(part), args.encode_batch):
            mini = part[j:j + args.encode_batch]
            with torch.no_grad():
                vecs = model.encode([c["content"] for c in mini], batch_size=args.encode_batch,
                                    normalize_embeddings=True, show_progress_bar=False)
            rows.extend(chunk_to_row(c, v.tolist()) for c, v in zip(mini, vecs))
            if args.sleep_encode:
                time.sleep(args.sleep_encode)
        client.upsert(collection_name=COLLECTION_V2, data=rows)
        torch.cuda.empty_cache()
        print(f"{i + len(part)}/{len(todo)}  {round(time.time() - t0, 1)}s  "
              f"显存 {round(torch.cuda.memory_allocated() / 1024 / 1024)}MB", flush=True)
        if args.sleep_insert:
            time.sleep(args.sleep_insert)

    client.flush(COLLECTION_V2)
    print("完成，v2 行数:", client.query(COLLECTION_V2, filter="", output_fields=["count(*)"]))
    print("显存峰值 MB:", round(torch.cuda.max_memory_allocated() / 1024 / 1024, 1))


if __name__ == "__main__":
    main()
