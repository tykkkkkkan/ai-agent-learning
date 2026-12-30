"""造小测试集：30 道题 → data/eval/testset_small.json

来源全是「表格类 chunk」（字段清楚、答案唯一）：
  - 15 道分数线题：doc_type=分数线 的表格 chunk
  - 15 道招生人数据：doc_type=专业目录 的表格 chunk
每题带 gold_chunk_id（正确答案就是这条 chunk）。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/build_testset.py
"""
import glob
import json
import os
import random
import re

CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
OUT = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_small.json"
random.seed(20261230)


def fields_of(content: str) -> dict:
    """把「【...】a: b ; c: d」拆成 {a: b, c: d}"""
    body = content.split("】", 1)[-1]
    out = {}
    for part in body.split(" ; "):
        if ": " in part:
            k, v = part.split(": ", 1)
            out[k.strip()] = v.strip()
    return out


def load_all():
    rows = []
    for f in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        rows.extend(json.load(open(f, encoding="utf-8")))
    return rows


def main():
    allc = load_all()

    # ---- 分数线题 ----
    line_cands = []
    for c in allc:
        if c["doc_type"] != "分数线" or c["kind"] != "table":
            continue
        f = fields_of(c["content"])
        name = f.get("代码及名称") or f.get("专业学位类别") or f.get("专业") or ""
        if not name or len(name) > 30:
            continue
        vals = [v for k, v in f.items() if k not in ("代码及名称", "专业学位类别", "专业")]
        if not any(re.search(r"\d", v) for v in vals):
            continue
        line_cands.append((c, name))

    # ---- 招生人数据 ----
    major_cands = []
    for c in allc:
        if c["doc_type"] != "专业目录" or c["kind"] != "table":
            continue
        f = fields_of(c["content"])
        name = f.get("专业名称", "")
        cnt = f.get("招生人数", "")
        if not name or not re.fullmatch(r"\d+", cnt):
            continue
        dept = f.get("院系") or f.get("院系所") or ""
        code = f.get("专业代码") or f.get("专业") or ""
        major_cands.append((c, name, cnt, dept, code))

    print("分数线候选", len(line_cands), "招生人数候选", len(major_cands))

    out = []
    used = set()
    for c, name in random.sample(line_cands, 10):
        q = f"{c['school']} {c['year']} 年 {name} 的复试分数线是多少？"
        out.append({"id": f"L{len(out) + 1:02d}", "question": q, "gold_chunk_id": c["chunk_id"],
                    "gold_school": c["school"], "gold_year": c["year"], "gold_doc_type": c["doc_type"],
                    "source": "分数线-table"})
        used.add(c["chunk_id"])

    for c, name, cnt, dept, code in random.sample(major_cands, 10):
        q = f"{c['school']} {c['year']} 年{dept}{name}专业的招生人数是多少？" if dept else \
            f"{c['school']} {c['year']} 年{name}专业的招生人数是多少？"
        out.append({"id": f"M{len(out) - 14:02d}", "question": q, "gold_chunk_id": c["chunk_id"],
                    "gold_school": c["school"], "gold_year": c["year"], "gold_doc_type": c["doc_type"],
                    "source": "专业目录-table"})

    manual = os.path.join(os.path.dirname(OUT), "manual_small.json")
    if os.path.exists(manual):
        out.extend(json.load(open(manual, encoding="utf-8")))

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("写出", OUT, len(out), "题")
    for x in out[:5]:
        print(" ", x["id"], x["question"], "->", x["gold_chunk_id"])


if __name__ == "__main__":
    main()
