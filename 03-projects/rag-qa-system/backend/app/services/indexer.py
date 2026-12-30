"""Milvus 建索引：collection schema / 写数据 的定义。

v1  collection: rag_chunks      （只有 dense 向量）
v2  collection: rag_chunks_v2   （dense + Milvus 内置 BM25 稀疏向量，供 hybrid_search）

字段：
  chunk_id      VARCHAR  主键
  dense_vector  FLOAT_VECTOR(1024)  HNSW + COSINE（BGE-M3 出）
  sparse        SPARSE_FLOAT_VECTOR  BM25 function 自动生成（v2）
  content       VARCHAR  原文（v2 里 enable_analyzer=True，中文 jieba 分词）
  school/year/doc_type/title_path/kind  VARCHAR  （标量过滤）
  page          INT64
  doc_id        VARCHAR
"""
from pymilvus import DataType, Function, FunctionType

COLLECTION = "rag_chunks"
COLLECTION_V2 = "rag_chunks_v2"
DIM = 1024
EMBED_MODEL_PATH = r"D:/01-项目/rag-knowledge-qa/data/models/bge-m3"

MAX_HNSW_M = 16
EF_CONSTRUCTION = 200
ANALYZER_CN = {"type": "chinese"}


def _common_scalar_fields(schema):
    schema.add_field(field_name="school", datatype=DataType.VARCHAR, max_length=64)
    schema.add_field(field_name="year", datatype=DataType.VARCHAR, max_length=8)
    schema.add_field(field_name="doc_type", datatype=DataType.VARCHAR, max_length=16)
    schema.add_field(field_name="title_path", datatype=DataType.VARCHAR, max_length=512)
    schema.add_field(field_name="kind", datatype=DataType.VARCHAR, max_length=16)
    schema.add_field(field_name="page", datatype=DataType.INT64)
    schema.add_field(field_name="doc_id", datatype=DataType.VARCHAR, max_length=32)


def make_schema(client):
    schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
    schema.add_field(field_name="chunk_id", datatype=DataType.VARCHAR, is_primary=True, max_length=64)
    schema.add_field(field_name="dense_vector", datatype=DataType.FLOAT_VECTOR, dim=DIM)
    schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=4096)
    _common_scalar_fields(schema)
    return schema


def make_schema_v2(client):
    """v2：content 带中文 analyzer + sparse 字段 + BM25 function"""
    schema = client.create_schema(auto_id=False, enable_dynamic_field=False)
    schema.add_field(field_name="chunk_id", datatype=DataType.VARCHAR, is_primary=True, max_length=64)
    schema.add_field(field_name="dense_vector", datatype=DataType.FLOAT_VECTOR, dim=DIM)
    schema.add_field(field_name="content", datatype=DataType.VARCHAR, max_length=4096,
                     enable_analyzer=True, analyzer_params=ANALYZER_CN)
    schema.add_field(field_name="sparse", datatype=DataType.SPARSE_FLOAT_VECTOR)
    _common_scalar_fields(schema)
    schema.add_function(Function(
        name="bm25_content",
        function_type=FunctionType.BM25,
        input_field_names=["content"],
        output_field_names=["sparse"],
    ))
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


def make_index_params_v2(client):
    ip = make_index_params(client)
    ip.add_index(field_name="sparse", index_type="SPARSE_INVERTED_INDEX", metric_type="BM25")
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


def recreate_collection_v2(client, name: str = COLLECTION_V2):
    if client.has_collection(name):
        client.drop_collection(name)
    client.create_collection(
        collection_name=name,
        schema=make_schema_v2(client),
        index_params=make_index_params_v2(client),
    )
    return name


def chunk_to_row(c: dict, vec: list[float]) -> dict:
    """chunk dict + 向量 → Milvus 一行（v1/v2 通用；v2 的 sparse 由 Milvus 自动算，不要填）"""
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
