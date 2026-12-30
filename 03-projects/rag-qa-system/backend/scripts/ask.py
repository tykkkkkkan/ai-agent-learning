"""命令行问答：检索（hybrid → rerank）→ 生成（System Prompt + 上下文）→ 结构化答案。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/ask.py --q "复旦 2025 计算机专硕复试线多少"
    ... --q "..." --top 3     # 少给几条资料
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.prompts import arrange  # noqa: E402
from app.services.generator import generate  # noqa: E402
from app.services.retriever import retrieve  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--q", required=True)
    ap.add_argument("--top", type=int, default=5)
    args = ap.parse_args()

    hits = retrieve(args.q, top=args.top)
    ordered = arrange(hits)          # 和 prompt 里编号顺序一致（lost-in-the-middle 重排）
    out = generate(args.q, hits)

    print("问题:", args.q)
    print("found:", out.get("found"), "| citations:", out.get("citations"))
    print("答案:", out.get("answer"))
    print("\n引用资料（编号 = prompt 里的 [n]）:")
    for i, c in enumerate(ordered, 1):
        print(f"[{i}] {c['school']} {c['year']} {c['doc_type']} | {c['content'][:70].replace(chr(10), ' ')}")


if __name__ == "__main__":
    main()
