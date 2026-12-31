"""对 data/cleaned 跑切块，写 data/chunks/ + data/chunk_stats.json。"""
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.chunker import chunk_doc  # noqa: E402

CLEANED = r"D:/01-项目/rag-knowledge-qa/data/cleaned"
OUT = r"D:/01-项目/rag-knowledge-qa/data/chunks"
STATS = r"D:/01-项目/rag-knowledge-qa/data/chunk_stats.json"


def main():
    st = {"docs": 0, "chunks": 0, "table": 0, "text": 0, "chars": 0, "max": 0}
    for school in sorted(os.listdir(CLEANED)):
        sp = os.path.join(CLEANED, school)
        if not os.path.isdir(sp):
            continue
        od = os.path.join(OUT, school)
        os.makedirs(od, exist_ok=True)
        for fn in os.listdir(sp):
            blocks = json.load(open(os.path.join(sp, fn), encoding="utf-8"))
            if not blocks:
                # 清洗完什么都不剩：旧的 chunk 文件要写成空，不然上一版的 chunk 会留在索引里
                json.dump([], open(os.path.join(od, fn), "w", encoding="utf-8"))
                continue
            doc_id = hashlib.md5(f"{school}/{fn}".encode("utf-8")).hexdigest()[:10]
            chunks = chunk_doc(school, fn, doc_id, blocks)
            st["docs"] += 1
            st["chunks"] += len(chunks)
            st["table"] += sum(1 for c in chunks if c.kind == "table")
            st["text"] += sum(1 for c in chunks if c.kind == "text")
            st["chars"] += sum(c.chars for c in chunks)
            st["max"] = max([st["max"]] + [c.chars for c in chunks])
            with open(os.path.join(od, fn), "w", encoding="utf-8") as f:
                json.dump([c.to_dict() for c in chunks], f, ensure_ascii=False)
    if st["chunks"]:
        st["avg_chars"] = round(st["chars"] / st["chunks"])
    json.dump(st, open(STATS, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(st)


if __name__ == "__main__":
    main()
