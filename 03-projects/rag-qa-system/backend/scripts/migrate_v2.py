"""把 rag_chunks（v1）的 54,826 条原样搬到 rag_chunks_v2（带 BM25 稀疏向量）。

重点：dense_vector 直接从旧表读出来写新表——**不重算 embedding，不占 GPU**；
sparse 字段由 Milvus 的 BM25 function 在插入时自动生成，insert 时不要给 sparse 赋值。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/migrate_v2.py
"""
import os
import sys
import time

from pymilvus import MilvusClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.indexer import COLLECTION, COLLECTION_V2, recreate_collection_v2  # noqa: E402

MILVUS_URI = "http://localhost:19530"
FIELDS = ["chunk_id", "dense_vector", "content", "school", "year", "doc_type",
          "title_path", "kind", "page", "doc_id"]
READ_BATCH = 1000
INSERT_BATCH = 256


def main():
    client = MilvusClient(uri=MILVUS_URI)
    recreate_collection_v2(client)
    print("v2 collection 已建好:", COLLECTION_V2)

    it = client.query_iterator(collection_name=COLLECTION, batch_size=READ_BATCH,
                               filter="", output_fields=FIELDS)
    n, t0 = 0, time.time()
    while True:
        batch = it.next()
        if not batch:
            break
        for i in range(0, len(batch), INSERT_BATCH):
            client.insert(collection_name=COLLECTION_V2, data=batch[i:i + INSERT_BATCH])
        n += len(batch)
        print(f"{n}  {round(time.time() - t0, 1)}s", flush=True)
    it.close()

    client.flush(COLLECTION_V2)
    cnt = client.query(COLLECTION_V2, filter="", output_fields=["count(*)"])
    print("v2 行数:", cnt)


if __name__ == "__main__":
    main()
