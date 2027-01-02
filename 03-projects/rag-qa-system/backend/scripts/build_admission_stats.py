"""拟录取 / 复试名单 → 只保留聚合信息（人数 / 分数），不落姓名。

原始名单（PDF / XLS）放 data/raw_pii/（不进 RAG、不进 git），这里只出聚合：
    data/structured/admission_stats.jsonl
每行：school / year / college / major_code / major_name / admitted /
      init_min / init_max / init_avg / total_min / total_max / source_doc / grade

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/build_admission_stats.py [--school 复旦大学]
"""
import argparse
import glob
import json
import os
import re
import statistics
import sys

import pandas as pd
import pdfplumber

ROOT = r"D:/01-项目/rag-knowledge-qa"
PII = os.path.join(ROOT, "data", "raw_pii")
OUT = os.path.join(ROOT, "data", "structured", "admission_stats.jsonl")


def num(x):
    try:
        return float(str(x).replace(",", "").strip())
    except Exception:
        return None


def parse_pdf(pdf_path: str) -> list[dict]:
    """复旦的名单 PDF：只有 复试院系，没有专业。按院系聚合。"""
    agg: dict[tuple, dict] = {}
    with pdfplumber.open(pdf_path) as pdf:
        for pg in pdf.pages:
            for tb in pg.extract_tables():
                for r in tb:
                    if not r or len(r) < 6 or (r[0] and "考生编号" in str(r[0])):
                        continue
                    college = (r[2] or "").strip()
                    init, total = num(r[3]), num(r[5])
                    if not college:
                        continue
                    d = agg.setdefault((college, "", ""), {"init": [], "total": []})
                    if init is not None:
                        d["init"].append(init)
                    if total is not None:
                        d["total"].append(total)
    return [{"college": k[0], "major_code": "", "major_name": "", **v} for k, v in agg.items()]


def parse_xls(xls_path: str) -> list[dict]:
    """交大的 xls：有 院系 / 专业代码 / 专业名称 / 初试成绩 / 综合成绩（列名各年略有差异）。"""
    xl = pd.ExcelFile(xls_path)
    agg: dict[tuple, dict] = {}
    for sh in xl.sheet_names:
        df = xl.parse(sh, header=None)
        hdr = -1
        for i in range(min(8, len(df))):
            row = [str(x) for x in df.iloc[i].tolist()]
            if any("姓名" in c or "考生编号" in c for c in row):
                hdr = i
                break
        if hdr < 0:
            continue
        cols = [str(x).strip() for x in df.iloc[hdr].tolist()]
        body = df.iloc[hdr + 1:].reset_index(drop=True)
        body.columns = cols

        def col(*names):
            for n in names:
                for c in cols:
                    if n in c:
                        return c
            return None

        c_college = col("拟录取院系名称", "院系名称", "院系")
        c_code = col("专业代码")
        c_name = col("拟录取专业", "专业名称")
        c_init = col("初试成绩", "初试总")
        c_total = col("综合成绩", "总成绩", "总分")
        if not c_college:
            continue
        for _, r in body.iterrows():
            college = str(r.get(c_college) or "").strip()
            if not college or college == "nan":
                continue
            code = str(r.get(c_code) or "").strip() if c_code else ""
            name = str(r.get(c_name) or "").strip() if c_name else ""
            init = num(r.get(c_init)) if c_init else None
            total = num(r.get(c_total)) if c_total else None
            d = agg.setdefault((college, code, name), {"init": [], "total": []})
            if init is not None:
                d["init"].append(init)
            if total is not None:
                d["total"].append(total)
    out = []
    for (college, code, name), v in agg.items():
        if not v["init"] and not v["total"]:
            continue
        out.append({"college": college, "major_code": code, "major_name": name, **v})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", default="")
    args = ap.parse_args()
    schools = [args.school] if args.school else [d for d in os.listdir(PII) if os.path.isdir(os.path.join(PII, d))]
    rows = []
    for s in schools:
        for p in sorted(glob.glob(os.path.join(PII, s, "*"))):
            fn = os.path.basename(p)
            if not re.search(r"(拟录取|复试名单)", fn):
                continue
            m = re.match(r"(\d{4})", fn)
            year = m.group(1) if m else ""
            try:
                agg = parse_pdf(p) if fn.lower().endswith(".pdf") else parse_xls(p)
            except Exception as e:
                print("FAIL", fn[:50], str(e)[:80])
                continue
            n_people = 0
            for d in agg:
                init, total = d.pop("init"), d.pop("total")
                n_people += len(init or total or [])
                rows.append({
                    "school": s, "year": year, **d,
                    "admitted": len(init) if init else len(total),
                    "init_min": min(init) if init else None,
                    "init_max": max(init) if init else None,
                    "init_avg": round(statistics.mean(init), 1) if init else None,
                    "total_min": min(total) if total else None,
                    "total_max": max(total) if total else None,
                    "source_doc": fn, "grade": "官方",
                })
            print(s, year, fn[:44], "组", len(agg), "人数", n_people, flush=True)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("写出", OUT, len(rows), "行")


if __name__ == "__main__":
    main()
