"""检索试验命令行 —— 第 1 步：向量检索基线。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/search.py --q "复旦 2025 计算机专硕复试线" --k 5
    ... --k 20 --filter 'school == "复旦大学" and year == "2025"'
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.retriever import dense_search  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--q", required=True, help="查询语句")
    ap.add_argument("--k", type=int, default=5, help="返回条数")
    ap.add_argument("--filter", default=None, help='标量过滤，如 \'school == "复旦大学"\'')
    args = ap.parse_args()

    t0 = time.time()
    hits = dense_search(args.q, k=args.k, flt=args.filter)
    ms = (time.time() - t0) * 1000

    print(f"[{len(hits)} 条, {ms:.0f} ms]  q={args.q}  filter={args.filter}")
    for i, h in enumerate(hits, 1):
        text = h["content"][:80].replace("\n", " ")
        print(f"{i}. {h['score']:.4f} | {h['school']} {h['year']} {h['doc_type']} {h['kind']} | {text}")


if __name__ == "__main__":
    main()
