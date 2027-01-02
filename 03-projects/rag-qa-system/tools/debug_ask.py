"""一题一题看主链路里到底哪一步断了：槽位 → 改写 → 检索命中 → 模型说啥。

用法：
  PYTHONPATH= backend/.venv/Scripts/python.exe tools/debug_ask.py "上海大学 2025 年计算机专硕复试线是多少？"
"""
import sys

sys.path.insert(0, r"D:/01-项目/rag-knowledge-qa/backend")

from app.services import pipeline as P
from app.services import slots as S
from app.services.generator import generate
from app.services.query_rewrite import multi_query
from app.services.retriever import retrieve_multi


def debug(q: str):
    sl = S.extract(q, [])
    print("槽位:", S.to_display(sl), "| degree=", sl.get("degree"), "| code=", sl.get("code"))
    rws = multi_query(q)
    print("改写:", len(rws))
    for r in rws:
        print("   -", r[:100])
    flt = None
    if sl.get("school") and sl["school"] in (S._meta().get("schools") or {}):
        flt = f'school == "{sl["school"]}"'
    hits = retrieve_multi(q, rws, top=8, flt=flt)
    print(f"top{len(hits)} 命中:")
    for i, h in enumerate(hits):
        c = (h.get("content") or "").replace("\n", " ")
        print(f"  [{i}] {h.get('year')} {h.get('doc_type')} rerank={h.get('rerank_score', 0):.3f} | {c[:110]}")
    out = generate(q, hits)
    print("模型:", "found=", out.get("found"), "|", (out.get("answer") or "")[:200].replace("\n", " "))


if __name__ == "__main__":
    debug(sys.argv[1] if len(sys.argv) > 1 else "上海大学 2025 年计算机专硕复试线是多少？")
