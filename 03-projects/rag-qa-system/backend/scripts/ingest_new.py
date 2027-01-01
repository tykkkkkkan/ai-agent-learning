"""单篇增量入库：parse → clean → chunk → 嵌入 → 写 rag_chunks_v2（同一篇先删旧行，幂等可重跑）。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/ingest_new.py \\
        --school 上海交通大学 --new            # 该学校 raw 里还没进 chunks 的文件
    ... --file "D:/01-项目/rag-knowledge-qa/data/raw/上海交通大学/xxx.pdf"   # 指定一篇
    ... --dry-run                             # 只跑到切块，不入库

打印每一步耗时 → 「从文档到可检索」的时间就是它们的和。
"""
import argparse
import hashlib
import json
import os
import sys
import time

from pymilvus import MilvusClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.chunker import chunk_doc  # noqa: E402
from app.services.cleaner import clean_blocks  # noqa: E402
from app.services.embedder import embed_texts  # noqa: E402
from app.services.indexer import COLLECTION_V2, chunk_to_row  # noqa: E402
from app.services.parser import parse_any  # noqa: E402

ROOT = r"D:/01-项目/rag-knowledge-qa/data"
RAW = os.path.join(ROOT, "raw")
PARSED = os.path.join(ROOT, "parsed")
CLEANED = os.path.join(ROOT, "cleaned")
CHUNKS = os.path.join(ROOT, "chunks")
MILVUS_URI = "http://localhost:19530"
BATCH = 64


def ingest_one(client, school: str, raw_path: str, dry_run: bool = False) -> dict:
    t0 = time.time()
    fn = os.path.basename(raw_path)
    key = fn + ".json"                      # 跟 parse/clean/chunk 三个脚本的命名一致
    doc_id = hashlib.md5(f"{school}/{key}".encode("utf-8")).hexdigest()[:10]

    for d in (PARSED, CLEANED, CHUNKS):
        os.makedirs(os.path.join(d, school), exist_ok=True)

    blocks = parse_any(raw_path)
    t1 = time.time()
    with open(os.path.join(PARSED, school, key), "w", encoding="utf-8") as f:
        json.dump([b.to_dict() for b in blocks], f, ensure_ascii=False)

    cleaned, _ = clean_blocks([b.to_dict() for b in blocks])
    t2 = time.time()
    with open(os.path.join(CLEANED, school, key), "w", encoding="utf-8") as f:
        json.dump(cleaned, f, ensure_ascii=False)

    # 壳页面 / 导航垃圾：清洗完字数太少就别进库（不然又是「假 chunk 挤掉真资料」）
    chars = sum(len(b.get("text") or "") + sum(len(c) for row in (b.get("rows") or []) for c in row)
                for b in cleaned)
    junk = chars < 400
    chunks = chunk_doc(school, key, doc_id, cleaned) if (cleaned and not junk) else []
    t3 = time.time()
    with open(os.path.join(CHUNKS, school, key), "w", encoding="utf-8") as f:
        json.dump([c.to_dict() for c in chunks], f, ensure_ascii=False)

    out = {"school": school, "file": fn, "doc_id": doc_id, "blocks": len(blocks),
           "cleaned": len(cleaned), "chars": chars, "junk": junk, "chunks": len(chunks),
           "t_parse": round(t1 - t0, 1), "t_clean": round(t2 - t1, 1), "t_chunk": round(t3 - t2, 1)}
    if dry_run or junk:
        return out

    client.delete(collection_name=COLLECTION_V2, filter=f'doc_id == "{doc_id}"')
    rows = 0
    for i in range(0, len(chunks), BATCH):
        part = chunks[i:i + BATCH]
        vecs = embed_texts([c.content for c in part])
        client.upsert(collection_name=COLLECTION_V2, data=[chunk_to_row(c.to_dict(), v) for c, v in zip(part, vecs)])
        rows += len(part)
    t4 = time.time()
    client.flush(COLLECTION_V2)
    out.update({"rows": rows, "t_embed": round(t4 - t3, 1), "t_total": round(t4 - t0, 1)})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--new", action="store_true", help="该学校 raw 里还没进 data/chunks 的文件")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    jobs = []   # (school, raw_path)
    if args.file:
        school = args.school or os.path.basename(os.path.dirname(args.file))
        jobs.append((school, args.file))
    else:
        schools = [args.school] if args.school else sorted(
            d for d in os.listdir(RAW) if os.path.isdir(os.path.join(RAW, d)))
        for s in schools:
            for fn in sorted(os.listdir(os.path.join(RAW, s))):
                if os.path.isfile(os.path.join(RAW, s, fn)) and \
                        not os.path.exists(os.path.join(CHUNKS, s, fn + ".json")):
                    jobs.append((s, os.path.join(RAW, s, fn)))

    print("待入库文件:", len(jobs))
    client = None if args.dry_run else MilvusClient(uri=MILVUS_URI)
    for s, p in jobs:
        try:
            r = ingest_one(client, s, p, dry_run=args.dry_run)
            print(json.dumps(r, ensure_ascii=False), flush=True)
        except Exception as e:
            print("FAIL", s, os.path.basename(p), str(e)[:120], flush=True)


if __name__ == "__main__":
    main()
