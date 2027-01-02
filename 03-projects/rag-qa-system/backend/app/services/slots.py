"""查询理解：从一句话里认 学校 / 年份 / 专业 / 学硕专硕 四个槽位。

规则能认的就不问模型：
  学校  研招网 936 所名单 + 语料里 186 所 + 常见简称（简称只在全名唯一时才自动生成，
        「复旦」可以，「北京」不行）
  年份  正则（20xx）
  学位  学硕 / 学术学位 / 学术型  ↔  专硕 / 专业学位 / 专业型
  专业  先对齐 data/meta.json 里的专业名称（专业目录里抽出来的），对不上就把剩下的中文短语当专业
认不出的槽位留空字符串，交给上层决定是反问还是照答。
"""
from __future__ import annotations

import json
import re

META = r"D:/01-项目/rag-knowledge-qa/data/meta.json"
SCHOOLS = r"D:/01-项目/rag-knowledge-qa/data/all_schools.json"

# 考生常用的简称（华科、深大这类不是全称前缀，只能手写）
ALIAS = {
    "浙大": "浙江大学", "复旦": "复旦大学", "南开": "南开大学", "同济": "同济大学",
    "北大": "北京大学", "清华": "清华大学", "人大": "中国人民大学", "南大": "南京大学",
    "武大": "武汉大学", "华科": "华中科技大学", "中大": "中山大学", "深大": "深圳大学",
    "福大": "福州大学", "河科大": "河南科技大学", "上交": "上海交通大学", "西交": "西安交通大学",
    "华工": "华南理工大学", "华东师大": "华东师范大学", "华师": "华中师范大学", "上大": "上海大学",
    "苏大": "苏州大学", "郑大": "郑州大学", "湖大": "湖南大学", "东大": "东南大学",
    "哈工大": "哈尔滨工业大学", "中科大": "中国科学技术大学", "北航": "北京航空航天大学",
    "北邮": "北京邮电大学", "北理工": "北京理工大学", "暨大": "暨南大学", "广外": "广东外语外贸大学",
    "合工大": "合肥工业大学", "华政": "华东政法大学", "上财": "上海财经大学", "央财": "中央财经大学",
    "中南财大": "中南财经政法大学", "西政": "西南政法大学", "北外": "北京外国语大学", "上外": "上海外国语大学",
    "南航": "南京航空航天大学", "南理工": "南京理工大学", "河海": "河海大学", "江南": "江南大学",
    "东华": "东华大学", "华理": "华东理工大学", "上理": "上海理工大学", "上师": "上海师范大学",
    "杭电": "杭州电子科技大学", "宁大": "宁波大学", "温大": "温州大学", "安大": "安徽大学",
    "海大": "中国海洋大学", "山大": "山东大学", "川大": "四川大学", "重大": "重庆大学",
    "兰大": "兰州大学", "吉大": "吉林大学", "大工": "大连理工大学", "东师": "东北师范大学",
    "电科": "电子科技大学", "西电": "西安电子科技大学", "北交": "北京交通大学", "北科": "北京科技大学",
    "北师大": "北京师范大学", "华南师大": "华南师范大学", "陕西师大": "陕西师范大学",
    "东北师大": "东北师范大学", "广西师大": "广西师范大学", "福建师大": "福建师范大学",
    "南京师大": "南京师范大学", "湖南师大": "湖南师范大学", "安徽师大": "安徽师范大学",
    "云南师大": "云南师范大学", "河北师大": "河北师范大学", "山西师大": "山西师范大学",
    "四川师大": "四川师范大学", "山东师大": "山东师范大学", "江西师大": "江西师范大学",
    "对外经贸": "对外经济贸易大学", "对外经贸大学": "对外经济贸易大学", "贸大": "对外经济贸易大学",
    "中传": "中国传媒大学", "北外": "北京外国语大学", "上外": "上海外国语大学",
    "中南": "中南大学", "南农": "南京农业大学", "华中农大": "华中农业大学",
    "中国农大": "中国农业大学", "北林": "北京林业大学", "南林": "南京林业大学",
    "上海交大": "上海交通大学", "上交大": "上海交通大学", "西安交大": "西安交通大学", "西交大": "西安交通大学",
    "北京交大": "北京交通大学", "北交大": "北京交通大学", "西南交大": "西南交通大学", "重庆交大": "重庆交通大学",
    "华东交大": "华东交通大学", "大连交大": "大连交通大学", "兰州交大": "兰州交通大学",
}

# 有歧义、不能自己拍板的简称 → 反问时把候选全列出来让用户选
AMBIG = {
    "交大": ["上海交通大学", "西安交通大学", "北京交通大学", "西南交通大学"],
    "科大": ["中国科学技术大学", "华中科技大学", "电子科技大学", "西安电子科技大学"],
}

YEAR_RE = re.compile(r"(20\d{2})")
# 考生也常说「24 年 / 25 届」：两位年份只在 20~30 之间认（"20年" 这种可能是别的意思）
SHORT_YEAR_RE = re.compile(r"(?<!\d)(\d{2})\s*[年届]")
# 口语叫法 → 语料里的写法（改写、对齐专业名时用）
MAJOR_ALIAS = {
    "计科": "计算机",
    "软件工程专硕": "软件工程",
    "网安": "网络空间安全",
    "信通": "信息与通信工程",
    "控制": "控制科学与工程",
    "电子信息工程": "电子信息",
}
CODE_RE = re.compile(r"(?<!\d)(\d{4}|\d{6})(?!\d)")
DEGREE_ACAD = re.compile(r"学硕|学术学位|学术型")
DEGREE_PRO = re.compile(r"专硕|专业学位|专业型")
ASK_PRO_RE = re.compile(r"(分数线|复试线|复试|招生|招多少|考试科目|考什么|学费|报录比|多少分|学制|调剂)")

# 从问题里剥掉的口水词 / 问法词（剩下的中文就当专业名）
STOP_WORDS = [
    "请问", "想问", "请问一下", "查一下", "帮我查", "麻烦问", "想问一下",
    "复试分数线", "复试线", "分数线", "招生人数", "招生计划", "拟招生人数", "拟招生",
    "招多少人", "招生多少人", "招收多少人", "招多少个", "计划招收", "考试科目", "考什么科目",
    "考什么", "考哪几门", "学费", "报录比", "多少分", "是多少分", "是多少", "多少钱", "多少人",
    "线多少", "多少", "人数", "几", "线", "招",
    "怎么样", "有哪些", "是什么", "有没有", "需要多少", "学硕", "专硕", "学术学位", "专业学位",
    "学术型", "专业型", "专硕还是学硕", "学硕还是专硕", "研究生", "硕士", "考研",
    "专业", "研究方向", "方向", "统考", "推免",
    "呢", "吗", "的", "了", "啊", "呀", "么", "年", "级", "和", "与", "跟",
]

_cache: dict = {}


def _meta() -> dict:
    if "meta" not in _cache:
        try:
            _cache["meta"] = json.load(open(META, encoding="utf-8"))
        except Exception:
            _cache["meta"] = {"schools": {}, "majors": []}
    return _cache["meta"]


def school_alias() -> dict[str, str]:
    """别名 → 全称。全称自己也算别名。"""
    if "alias" in _cache:
        return _cache["alias"]
    names = set(_meta().get("schools", {}).keys())
    try:
        names |= {s["name"] for s in json.load(open(SCHOOLS, encoding="utf-8"))}
    except Exception:
        pass
    alias = {n: n for n in names}
    alias.update({k: v for k, v in ALIAS.items() if v in names or v in _meta().get("schools", {})})
    # 去掉「大学 / 学院」后缀，只在全名里唯一、且剩下 ≥3 字时才当简称。
    # 2 字的不收：「广西」→ 广西大学 会把「广西师大」错认成广西大学。
    shorts: dict[str, set] = {}
    for n in names:
        for suf in ("大学", "学院"):
            if n.endswith(suf) and len(n) - len(suf) >= 3:
                shorts.setdefault(n[:-len(suf)], set()).add(n)
    for s, owners in shorts.items():
        if s not in alias and len(owners) == 1:
            alias[s] = next(iter(owners))
    _cache["alias"] = alias
    return alias


def find_school(q: str) -> tuple[str, str]:
    """返回 (全称, 问题里出现的写法)；认不出返回 ("", "")。最长匹配优先。"""
    hits = [(a, full) for a, full in school_alias().items() if a and a in q]
    if not hits:
        return "", ""
    a, full = max(hits, key=lambda x: len(x[0]))
    return full, a


def find_major(q: str, rest: str = "") -> str:
    """先对齐专业目录里的专业名，对不上就把剩下的中文短语当专业。"""
    flat = re.sub(r"\s+", "", q or "")
    for a, b in MAJOR_ALIAS.items():        # 「计科」这类口语叫法先换成语料写法
        flat = flat.replace(a, b)
    for m in sorted(_meta().get("majors", []), key=len, reverse=True):
        if len(m) >= 2 and m in flat:
            return m
    text = rest if rest else q
    for w in sorted(STOP_WORDS, key=len, reverse=True):
        text = text.replace(w, " ")
    text = re.sub(r"\d+", " ", text)
    text = re.sub(r"[^\u4e00-\u9fff]", " ", text)
    cands = [x for x in text.split() if 2 <= len(x) <= 12]
    res = max(cands, key=len) if cands else ""
    return MAJOR_ALIAS.get(res, res)


def default_year(school: str) -> str:
    """没写年份时按「最近一年」：优先取该校有分数线的年份里最新的。"""
    s = (_meta().get("schools") or {}).get(school) or {}
    ys = s.get("line_years") or s.get("years") or []
    return ys[0] if ys else ""


def extract(question: str, history: list[dict] | None = None) -> dict:
    """一句话 → 槽位。

    history 只在「本轮没说学校」时兜底（指代消解没兜住的情况）。
    """
    q = question or ""
    school, said = find_school(q)
    rest = q.replace(said, " ") if said else q

    m = YEAR_RE.search(rest) or YEAR_RE.search(q)
    year = m.group(1) if m else ""
    if not year:                                    # 「24 年 / 25 届」这种两位写法
        ms = SHORT_YEAR_RE.search(rest) or SHORT_YEAR_RE.search(q)
        if ms and 20 <= int(ms.group(1)) <= 30:
            year = "20" + ms.group(1)

    degree = ""
    if DEGREE_ACAD.search(q):
        degree = "学硕"
    elif DEGREE_PRO.search(q):
        degree = "专硕"

    code = ""
    mc = CODE_RE.search(YEAR_RE.sub(" ", rest))
    if mc and (len(mc.group(1)) == 6 or mc.group(1).startswith("0")):
        code = mc.group(1)

    major = find_major(q, rest)

    # 本轮没学校：拿历史里上一轮的学校兜底
    if not school and history:
        for h in reversed(history):
            s2, _ = find_school(h.get("q") or "")
            if s2:
                school = s2
                break

    slots = {
        "school": school,
        "year": year,
        "degree": degree,
        "major": major,
        "code": code,
        "year_defaulted": False,
    }
    if school and not year:
        dy = default_year(school)
        if dy:
            slots["year"] = dy
            slots["year_defaulted"] = True
    return slots


def ambiguous_schools(q: str) -> tuple[str, list[str]]:
    """「交大」「科大」这种有歧义的简称 → (这个词, 候选全称列表)。没有就 ("", [])。"""
    known = _meta().get("schools", {})
    for short, cands in AMBIG.items():
        if short in (q or ""):
            in_corpus = [c for c in cands if c in known]
            return short, (in_corpus or cands)
    return "", []


def clarify(slots: dict, question: str = "") -> tuple[str, str]:
    """缺关键槽位就反问（F-07）。返回 (缺哪个, 反问的话)；不用反问返回 ("", "")。"""
    if not slots.get("school"):
        return "school", "你问的是哪所学校？"
    if not slots.get("major") and not slots.get("degree") and not slots.get("code") \
            and ASK_PRO_RE.search(question or ""):
        return "major", f"{slots['school']}的哪个专业？学硕还是专硕？"
    return "", ""


def to_display(slots: dict) -> dict:
    """给前端「识别结果行」用：没识别到的槽位写「未指定」。"""
    major = slots.get("major") or slots.get("code") or ""
    if major and slots.get("degree"):
        major = f"{major}（{slots['degree']}）"
    return {
        "year": slots.get("year") or "未指定",
        "school": slots.get("school") or "未指定",
        "major": major or "未指定",
        "year_defaulted": bool(slots.get("year_defaulted")),
    }
