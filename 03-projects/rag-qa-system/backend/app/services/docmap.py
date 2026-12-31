"""doc_id → 文档名（就是 data/chunks 下的文件名，去掉 .json）。

出处区要显示「这是哪份文件」，但 Milvus 里只存了 doc_id（md5(学校/文件名)[:10]）。
这里一次性扫目录建映射，进程内缓存；data/chunks 不在也能跑（只是文档名显示为空）。
"""
import glob
import hashlib
import os

CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"

_cache: dict | None = None


def _load() -> dict:
    global _cache
    if _cache is None:
        _cache = {}
        for p in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
            school = os.path.basename(os.path.dirname(p))
            fn = os.path.basename(p)
            did = hashlib.md5(f"{school}/{fn}".encode("utf-8")).hexdigest()[:10]
            _cache[did] = fn[:-5] if fn.endswith(".json") else fn
    return _cache


def doc_name(doc_id: str) -> str:
    if not doc_id:
        return ""
    return _load().get(doc_id, "")
