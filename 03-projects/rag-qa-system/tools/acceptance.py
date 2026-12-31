"""验收测试：按 PRD 的 AC-01~AC-10 拿真接口逐条打。

跑之前先起后端（8000）和 Milvus：
    PYTHONPATH= backend/.venv/Scripts/python.exe tools/acceptance.py
结果打印在屏幕上，同时落 data/eval/acceptance_report.json（每条：通过没通过 + 证据）。

判定都是真断言，不是「看着差不多」：
  有数字的看数字、有槽位的看槽位、该拒答的看 found=false、该反问的看 clarify。
"""
import argparse
import json
import random
import re
import sys
import time

import requests

API = "http://127.0.0.1:8000/api/ask"
TESTSET_100 = r"D:/01-项目/rag-knowledge-qa/data/eval/testset_100.json"
OUT = r"D:/01-项目/rag-knowledge-qa/data/eval/acceptance_report.json"

LATENCY: list[float] = []


def ask(question, history=None):
    t0 = time.time()
    r = requests.post(API, json={"question": question, "history": history or []}, timeout=180)
    LATENCY.append(round(time.time() - t0, 2))
    return r.status_code, r.json()


def check(name, ok, evidence):
    print(f"[{'PASS' if ok else 'FAIL'}] {name} —— {evidence}")
    return {"name": name, "pass": bool(ok), "evidence": evidence}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-ac10", type=int, default=10)
    ap.add_argument("--seed", type=int, default=20270101)
    args = ap.parse_args()

    out = []
    t0 = time.time()

    # ---- AC-01 输入校验 ----
    code_empty, d_empty = ask("   ")
    code_long, d_long = ask("复" * 201)
    code_ok, d_ok = ask("复旦大学 2025 年计算机专硕复试线是多少？")
    ok = (code_empty == 422 and "不能为空" in str(d_empty.get("detail"))
          and code_long == 422 and "最多 200 字" in str(d_long.get("detail")) and code_ok == 200)
    out.append(check("AC-01 200 字内可提交 / 空内容不能提交",
                     ok, f"空:{code_empty} {d_empty.get('detail')} | 201字:{code_long} {d_long.get('detail')} | 正常:{code_ok}"))

    # ---- AC-02 复旦 2025 计算机专硕复试线：总分线 / 单科线 / 招生人数 / 考试科目 ----
    ans = d_ok.get("answer") or ""
    has_total = "300" in ans
    has_single = "50" in ans and "75" in ans
    has_num = "305" in ans
    has_subject = any(k in ans for k in ("408", "思想政治理论", "英语", "数学"))
    out.append(check("AC-02 问复旦 2025 计算机专硕复试线 → 总分线/单科线/招生人数/考试科目",
                     d_ok.get("found") is True and has_total and has_single and has_num and has_subject,
                     f"found={d_ok.get('found')} 总分线300={has_total} 单科50/75={has_single} 招生305={has_num} 科目={has_subject} | {ans[:120]}"))

    # ---- AC-03 缺字段写「未收录」 ----
    _, d3 = ask("复旦大学 2025 年计算机专硕的学费是多少？")
    out.append(check("AC-03 缺字段写「未收录」", "未收录" in (d3.get("answer") or ""),
                     f"found={d3.get('found')} | {(d3.get('answer') or '')[:100]}"))

    # ---- AC-04 命中多个专业先列候选 ----
    _, d4 = ask("复旦大学 2025 年计算机招生人数是多少？")
    cands = d4.get("candidates") or []
    codes = sorted(c.get("code", "") for c in cands)
    out.append(check("AC-04 命中多个专业先列候选（学校+学院+专业代码）",
                     d4.get("clarify") == "major" and len(codes) >= 2 and all(c.get("college") for c in cands),
                     f"clarify={d4.get('clarify')} 候选={codes} | {(d4.get('answer') or '')[:90]}"))

    # ---- AC-05 识别结果行 ----
    sl = d_ok.get("slots") or {}
    out.append(check("AC-05 答案顶部有 年份 / 学校 / 专业 槽位",
                     sl.get("school") == "复旦大学" and sl.get("year") == "2025" and "计算机" in (sl.get("major") or ""),
                     f"slots={sl}"))

    # ---- AC-06 出处区：片段 + 文档名 + 位置 ----
    srcs = d_ok.get("sources") or []
    ok6 = bool(srcs) and all(s.get("snippet") and s.get("doc_name") and (s.get("page") or s.get("title_path"))
                             and s.get("school") and s.get("year") for s in srcs)
    out.append(check("AC-06 出处带原文片段 / 文档名 / 发布机构 / 年份 / 位置",
                     ok6, f"{len(srcs)} 条；首条 doc={(srcs[0]['doc_name'][:40] if srcs else '')} page={srcs[0].get('page') if srcs else ''} title={srcs[0].get('title_path') if srcs else ''}"))

    # ---- AC-07 多轮追问「学硕呢」 ----
    hist = [{"q": "复旦大学 2025 年计算机专硕复试线是多少？", "answer": ans[:200]}]
    _, d7 = ask("学硕呢？", hist)
    sa = d7.get("standalone") or ""
    out.append(check("AC-07 追问「学硕呢」→ 落到学硕、沿用学校年份",
                     d7.get("found") is True and "学硕" in sa and "复旦" in sa and "2025" in sa,
                     f"standalone={sa} found={d7.get('found')} | {(d7.get('answer') or '')[:80]}"))

    # ---- AC-08 无依据拒答 ----
    _, d8 = ask("清华大学 2025 年计算机复试分数线是多少？")
    out.append(check("AC-08 库里没有 → 明确说找不到、不编",
                     d8.get("found") is False and "没有找到" in (d8.get("answer") or "")
                     and not (d8.get("citations") or []),
                     f"found={d8.get('found')} | {d8.get('answer')}"))

    # ---- AC-09 缺学校反问 / 缺年份按最新并标注 ----
    _, d9a = ask("2025 年计算机专硕复试线是多少？")
    _, d9b = ask("复旦计算机专硕复试线是多少？")
    s9b = d9b.get("slots") or {}
    out.append(check("AC-09 缺学校→反问；缺年份→按最新年份并标注",
                     d9a.get("clarify") == "school" and "哪所学校" in (d9a.get("answer") or "")
                     and s9b.get("year_defaulted") is True and bool(s9b.get("year")),
                     f"缺学校: clarify={d9a.get('clarify')} 「{d9a.get('answer')}」 | 缺年份: slots={s9b}"))

    # ---- AC-10 问哪年答哪年（随机抽 10 条）----
    items = json.load(open(TESTSET_100, encoding="utf-8"))
    random.seed(args.seed)
    picked = random.sample(items, args.n_ac10)
    good, detail = 0, []
    for it in picked:
        _, d = ask(it["question"])
        s = d.get("slots") or {}
        # 「问哪年答哪年」比的是提问里说的年份，不是 gold 文档的文件年份（2027 年的名单可能是 2026 年 12 月发的）
        m = re.search(r"(20\d{2})", it["question"])
        asked_year = m.group(1) if m else ""
        year_ok = (s.get("year") == asked_year) if asked_year else bool(s.get("year"))
        aligned = s.get("school") == it.get("gold_school") and year_ok
        if aligned and (d.get("found") is True or d.get("clarify")):
            good += 1
        detail.append({"q": it["question"][:40], "gold": f"{it.get('gold_school')}/{it.get('gold_year')}",
                       "slots": f"{s.get('school')}/{s.get('year')}", "found": d.get("found"),
                       "src_years": sorted({x.get("year") for x in (d.get("sources") or []) if x.get("year")})})
    out.append(check(f"AC-10 问哪年答哪年（随机 {args.n_ac10} 条）", good == len(picked),
                     f"{good}/{len(picked)} 对齐；明细见报告"))

    n_pass = sum(1 for x in out if x["pass"])
    lat = sorted(LATENCY)
    p50 = lat[len(lat) // 2] if lat else 0
    p90 = lat[int(len(lat) * 0.9)] if lat else 0
    print(f"\n通过 {n_pass}/{len(out)}，总耗时 {time.time() - t0:.1f}s，"
          f"接口耗时 p50 {p50}s / p90 {p90}s / max {max(lat) if lat else 0}s（{len(lat)} 次请求）")
    json.dump({"time": time.strftime("%Y-%m-%d %H:%M:%S"), "passed": n_pass, "total": len(out),
               "latency": {"n": len(lat), "p50": p50, "p90": p90, "max": max(lat) if lat else 0},
               "items": out, "ac10_detail": detail}, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("报告:", OUT)
    sys.exit(0 if n_pass == len(out) else 1)


if __name__ == "__main__":
    main()
