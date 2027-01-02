"""从 data/chunks 统计两份小字典，给「查询理解」用（学校有哪些年份、语料里出现过哪些专业名）。

输出 data/meta.json：
  schools: {学校: {"years": [倒序], "line_years": [有分数线的年份, 倒序]}}
  majors : [专业名称, ...]（来自专业目录 chunk 里的「专业名称: X」，出现 ≥3 次才算）

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/build_meta.py
"""
import glob
import json
import os
import re

CHUNKS = r"D:/01-项目/rag-knowledge-qa/data/chunks"
OUT = r"D:/01-项目/rag-knowledge-qa/data/meta.json"

NOISE = {"专业学位", "学术学位", "学术型", "专业型", "全日制", "非全日制", "统考", "推免",
         "专业", "硕士", "博士", "硕士生", "博士生"}
SUFFIX = ("学院", "学系", "研究院", "研究所", "中心", "办公室", "处", "学校", "学部", "实验室")


def is_major(m: str) -> bool:
    if not (2 <= len(m) <= 20) or m in NOISE:
        return False
    if not re.search(r"[\u4e00-\u9fff]", m):      # 纯数字/符号不是专业名（补表格后出现过 260 / 273 这类）
        return False
    return not m.endswith(SUFFIX)


def main():
    schools: dict = {}
    majors: dict = {}
    for p in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        school = os.path.basename(os.path.dirname(p))
        d = schools.setdefault(school, {"years": set(), "line_years": set()})
        for c in json.load(open(p, encoding="utf-8")):
            y = c.get("year") or ""
            if y:
                d["years"].add(y)
                if c.get("doc_type") == "分数线":
                    d["line_years"].add(y)
            for m in re.findall(r"专业名称:\s*([^;；]+)", c.get("content") or ""):
                m = m.strip()
                if is_major(m):
                    majors[m] = majors.get(m, 0) + 1

    out = {
        "schools": {
            k: {"years": sorted(v["years"], reverse=True),
                "line_years": sorted(v["line_years"], reverse=True)}
            for k, v in schools.items()
        },
        "majors": [m for m, n in sorted(majors.items(), key=lambda x: -x[1]) if n >= 3],
    }
    json.dump(out, open(OUT, "w", encoding="utf-8"), ensure_ascii=False)
    print("学校", len(out["schools"]), "专业名", len(out["majors"]))


if __name__ == "__main__":
    main()
