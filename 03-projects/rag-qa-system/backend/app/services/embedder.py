"""BGE-M3 文本向量化：建库和查询共用这一份，保证两边是同一把尺子。

- 模型加载一次（懒加载），fp16 省显存
- 归一化后输出，配合 Milvus 的 COSINE
"""
import torch
from sentence_transformers import SentenceTransformer

MODEL_PATH = r"D:/01-项目/rag-knowledge-qa/data/models/bge-m3"
DEVICE = "cuda" if torch.cuda.is_available() else "cpu"
MAX_SEQ_LEN = 1024

_model = None


def get_model():
    global _model
    if _model is None:
        kw = {"model_kwargs": {"torch_dtype": torch.float16}} if DEVICE == "cuda" else {}
        _model = SentenceTransformer(MODEL_PATH, device=DEVICE, **kw)
        _model.max_seq_length = MAX_SEQ_LEN
    return _model


def embed_texts(texts, is_query=False):
    """list[str] → list[list[float]]（1024 维，已归一化）

    is_query 先留着：BGE-M3 允许给 query 加前缀/指令做非对称检索，目前两边都不加。
    """
    m = get_model()
    with torch.no_grad():
        v = m.encode(texts, batch_size=8, normalize_embeddings=True, show_progress_bar=False)
    return v.tolist()
