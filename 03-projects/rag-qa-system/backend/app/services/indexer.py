"""Milvus 建索引：collection schema / 写数据 的定义。

collection: rag_chunks
  chunk_id      VARCHAR  主键
  dense_vector  FLOAT_VECTOR(1024)  HNSW + COSINE（BGE-M3 出）
  content       VARCHAR  原文
  school/year/doc_type/title_path/kind  VARCHAR  （标量过滤）
  page          INT64
  doc_id        VARCHAR
"""
from pymilvus import DataType

COLLECTION = "rag_chunks"
DIM = 1024
EMBED_MODEL_PATH = r"D:/01-项目/rag-knowledge-qa/data/models/bge-m3"

MAX_HNSW_M = 16
EF_CONSTRUCTION = 200


def make_schema(client):
    schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
    schema.add_field(field_name="chunk_id", datatype=DataType.VARCHAR, is_primary=True, max_length=64)
    schema.add_field(field_name="dense_vector", datatype=DataType.FLOAT_VECTOR, dim=DIM)
    schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=4096)
    schema.add_field(field_name="school", datatype=DataType.VARCHAR, max_length=64)
    schema.add_field(field_name="year", datatype=DataType.VARCHAR, max_length=8)
    schema.add_field(field_name="doc_type", datatype=DataType.VARCHAR, max_length=16)
    schema.add_field(field_name="title_path", datatype=DataType.VARCHAR, max_length=512)
    schema.add_field(field_name="kind", datatype=DataType.VARCHAR, max_length=16)
    schema.add_field(field_name="page", datatype=DataType.INT64)
    schema.add_field(field_name="doc_id", datatype=DataType.VARCHAR, max_length=32)
    return schema


def make_index_params(client):
    ip = client.prepare_index_params()
    ip.add_index(
        field_name="dense_vector",
        index_type="HNSW",
        metric_type="COSINE",
        params={"M": MAX_HNSW_M, "efConstruction": EF_CONSTRUCTION},
    )
    return ip


def recreate_collection(client, name: str = COLLECTION):
    if client.has_collection(name):
        client.drop_collection(name)
    client.create_collection(
        collection_name=name,
        schema=make_schema(client),
        index_params=make_index_params(client),
    )
    return name


def chunk_to_row(c: dict, vec: list[float]) -> dict:
    """chunk dict + 向量 → Milvus 一行"""
    return {
        "chunk_id": c["chunk_id"],
        "dense_vector": vec,
        "content": (c.get("content") or "")[:1000],
        "school": c.get("school") or "",
        "year": c.get("year") or "",
        "doc_type": c.get("doc_type") or "",
        "title_path": (c.get("title_path") or "")[:120],
        "kind": c.get("kind") or "",
        "page": int(c.get("page") or 0),
        "doc_id": c.get("doc_id") or "",
    }
