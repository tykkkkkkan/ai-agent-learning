"""问答主链路：查询理解 → 反问 / 列候选 → 查询改写 → 混合检索 → 精排 → 生成。

/api/ask 和 dialogue.Dialogue 都走这一条，区别只在于有没有对话历史。

顺序和 PRD 对齐：
  F-07 缺学校 / 缺专业  → 先反问，不瞎答
  F-02 一个问题命中多个专业 → 先列候选（学校 + 学院 + 专业代码），不替用户挑
  F-05 多轮追问 → 先做指代消解，把「那它呢」补成完整问题
  F-06 没依据 → 模型 found=false + 建议（prompt 里定的）
"""
from __future__ import annotations

import re

from app.services import slots as S
from app.services.dialogue import rewrite_with_history
from app.services.generator import generate
from app.services.query_rewrite import multi_query
from app.services.retriever import hybrid_search, retrieve_multi

REFUSE = "提供的资料里没有找到相关内容，可以换个年份、学校或关键词再问"

_MAJOR_FIELDS = {
    "school": re.compile(r"院校:\s*([^;；]+)"),
    "college": re.compile(r"院系:\s*([^;；]+)"),
    "code": re.compile(r"专业代码:\s*([^;；]+)"),
    "major": re.compile(r"专业名称:\s*([^;；]+)"),
    "degree": re.compile(r"学位类别:\s*([^;；]+)"),
}


def parse_major_chunk(content: str) -> dict | None:
    """专业目录的 chunk 是「院校: X ; 院系: Y ; 专业代码: Z ; 专业名称: N ; 学位类别: D」，拆回字段。"""
    out = {}
    for k, pat in _MAJOR_FIELDS.items():
        m = pat.search(content or "")
        if not m:
            return None
        out[k] = m.group(1).strip()
    return out


def major_candidates(slots: dict, limit: int = 40) -> list[dict]:
    """问到的专业在招生目录里对得上几个「专业代码」？

    ≥2 个才算候选（比如「计算机」既能是 081200 学硕也能是 085400 专硕）。
    同一个代码挂在不同学院下不算——分数线按类别划，学院之间共用同一条线。
    """
    school, major = slots.get("school"), slots.get("major")
    if not school or not major or slots.get("code"):
        return []
    q = " ".join(x for x in (school, slots.get("year"), major, slots.get("degree"), "专业目录") if x)
    flt = f'school == "{school}" and doc_type == "专业目录"'
    hits = hybrid_search(q, k=limit, flt=flt)
    by_name: dict[str, dict] = {}
    by_college: dict[str, dict] = {}
    for h in hits:
        f = parse_major_chunk(h.get("content") or "")
        if not f:
            continue
        if slots.get("year") and h.get("year") != slots["year"]:
            continue
        if slots.get("degree") and f["degree"] != slots["degree"]:
            continue
        rec = {**f, "year": h.get("year", "")}
        if major in f["major"]:
            by_name.setdefault(f["code"], rec)
        elif major in f["college"]:
            by_college.setdefault(f["code"], rec)

    # 说了学硕/专硕：专业名里带这个词的优先（「计算机学硕」→ 081200 计算机科学与技术，
    # 不要被同学院下 083900 网络空间安全 这类只沾学院名的算进来）；
    # 没说学位：专业名对得上的 + 学院沾边的都算，命中 ≥2 个代码就列候选让用户挑。
    # 专业名里一个都没对上（如「12 管理学」是学科门类不是专业）→ 不列候选，照常答
    if not by_name and not slots.get("degree"):
        return []
    if slots.get("degree"):
        pool = by_name or by_college
    else:
        pool = {**by_college, **by_name}
    return list(pool.values()) if len(pool) >= 2 else []


def _candidate_answer(slots: dict, cands: list[dict]) -> dict:
    year = slots.get("year") or ""
    head = f"{year} 年{slots['school']}和「{slots['major']}」相关的专业有 {len(cands)} 个："
    lines = []
    for i, c in enumerate(cands, 1):
        deg = f"（{c['degree']}）" if c.get("degree") else ""
        lines.append(f"{i}. {c['college']} · {c['code']} {c['major']}{deg}")
    tail = "你想问哪一个？把专业代码或学硕 / 专硕补在问题里再问一次就行。"
    return {
        "found": None,
        "answer": "\n".join([head] + lines + [tail]),
        "citations": [],
        "sources": [],
        "candidates": cands,
        "clarify": "major",
    }


def answer(question: str, history: list[dict] | None = None, top: int = 8,
           use_rewrite: bool = True, use_candidates: bool = True) -> dict:
    """一句话（+历史）→ 完整答案 dict。字段：found / answer / citations / sources /
    slots / standalone / question /（clarify、candidates、rewrites 按需）。"""
    q = (question or "").strip()
    hist = history or []

    standalone = rewrite_with_history(hist, q) if hist else q
    slots = S.extract(standalone, hist)
    disp = S.to_display(slots)
    base = {"slots": disp, "standalone": standalone, "question": q}

    need, ask = S.clarify(slots, standalone)
    if need:
        # 说「交大/科大」这种有歧义的简称：别光问「哪所学校」，把候选摆出来让用户挑
        if need == "school":
            short, cands = S.ambiguous_schools(standalone)
            if cands:
                lines = [f"{i}. {c}" for i, c in enumerate(cands, 1)]
                return {"found": None, "clarify": "school",
                        "candidates": [{"school": c} for c in cands],
                        "answer": f"「{short}」可能是：\n" + "\n".join(lines) + "\n是哪一所？回全称或者序号都行。",
                        **base}
        return {"found": None, "answer": ask, "citations": [], "sources": [],
                "clarify": need, **base}

    if use_candidates:
        cands = major_candidates(slots)
        if cands:
            return {**_candidate_answer(slots, cands), **base}

    # 认出来的学校在库里 → 只在这所学校的 chunk 里检索（不然别的学校的分数线会被捞回来）
    flt = None
    if slots.get("school") and slots["school"] in (S._meta().get("schools") or {}):
        flt = f'school == "{slots["school"]}"'

    search_q = standalone
    if slots.get("year_defaulted") and slots.get("year"):
        search_q = f"{slots['year']} 年 {standalone}"   # 没写年份：按最近一年去查

    rewrites = multi_query(search_q) if use_rewrite else []
    hits = retrieve_multi(search_q, rewrites, top=top, flt=flt)
    out = generate(search_q, hits)

    out.update(base)
    if rewrites:
        out["rewrites"] = rewrites
    if out.get("answer") is None:
        out["answer"] = REFUSE
    # 拒答时把「库里到底有哪几年」说出来（问 2024 只有 2025 → 别让用户猜）
    if out.get("found") is False and slots.get("school"):
        info = (S._meta().get("schools") or {}).get(slots["school"]) or {}
        label, years = ("分数线年份", info.get("line_years")) if info.get("line_years") else ("年份", info.get("years"))
        if years and slots.get("year") and slots["year"] not in years:
            out["answer"] = f"{out['answer']}（{slots['school']} 目前收录的{label}：{'、'.join(years[:5])}，{slots['year']} 年未收录）"
    return out
