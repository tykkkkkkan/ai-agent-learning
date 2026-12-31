"""清洗：把 parser 产出的 blocks 打扫干净。

规则（针对本项目的招生文档）：
text 块
  1. 去页码行（"1/5"、"第 1 页"、"- 1 -"）
  2. 去模板页脚（版权所有 / ICP备 / 网站地图 / 您是第…位访客 / 技术支持 …）
  3. 去纯导航块（"首页"、"招生信息"、"更多"…）
  4. 去空/过短块（<5 字）
  5. 合并硬换行：中文之间的断行直接接上
table 块
  6. 单元格里的换行、多余空格压平
  7. 空行丢掉
  8. 同一条文档里完全相同的 text 块只留一个（导航重复）
"""
from __future__ import annotations

import re

BOILER_RE = re.compile(
    r"(版权所有|Copyright|ICP备|公网安备|网站地图|联系我们|加入收藏|设为首页|返回顶部|"
    r"技术支持|您是第.{0,12}位访客|管理员登录|旧版入口|主办单位|浏览次数|扫一扫分享)"
)
PAGE_RE = re.compile(r"^\s*(第\s*\d+\s*页|\d+\s*/\s*\d+|[-—–]\s*\d+\s*[-—–])\s*$")
NAV = {"首页", "上一页", "下一页", "返回", "返回顶部", "更多", "更多>>", "招生信息",
       "硕士招生", "博士招生", "招生简章", "招生目录", "通知公告", "联系我们", "关于我们", "网站首页"}
# 网页侧栏的院系链接：一整屏「心理中心 / 学生就业信息网 / 001马克思主义学院」这种短行，
# 攒进同一个 chunk 就会变成「复旦 2025 分数线」里一条满屏院系名的假 chunk，把真的分数线挤掉
NAV_ENTRY_RE = re.compile(
    r"^\d{2,4}\s*[\u4e00-\u9fff]{2,20}(学院|学部|学系|系|中心|研究院|研究所|实验室|学校|办公室|处)$"
)


def _is_nav_line(ln: str) -> bool:
    """短、无句子标点、无数字（或「代码+院系名」式链接条目）→ 是导航行。"""
    if len(ln) > 25:
        return False
    if re.search(r"[。；，、：！？;:,.!?]", ln):
        return False
    if NAV_ENTRY_RE.match(ln):
        return True
    return not re.search(r"\d", ln)


def _norm(s: str) -> str:
    s = (s or "").replace("\xa0", " ").replace("\u3000", " ")
    s = re.sub(r"[ \t]+", " ", s)
    return s.strip()


def _fix_broken_numbers(t: str) -> str:
    """HTML 里的 span 断开导致「202 7 年」「8 3 0人」：只在后面紧跟单位、且拼起来不超过 6 位时接上。"""
    pat = re.compile(
        r"(\d+(?:[ \t]\d+)+)(?=[ \t]*(?:年|人|个|元|分|%|％|名|所|篇|项|期|级|月|日|届|"
        r"门|条|次|天|岁|万|千|百|余))"
    )

    def _join(m):
        s = m.group(1).replace(" ", "").replace("\t", "")
        return s if len(s) <= 6 else m.group(1)

    return pat.sub(_join, t)


def _is_garbage(t: str) -> bool:
    """乱码/二进制占比太高的块（JS 报错页、压缩数据被当正文提取）。"""
    if not t:
        return True
    good = sum(
        1 for ch in t
        if ("\u4e00" <= ch <= "\u9fff") or ch.isdigit() or ("a" <= ch.lower() <= "z")
        or ch in " \n\t，。、；：！？（）【】《》“”‘’—…,.!?:;%()[]{}<>+-=/\"'"
    )
    return good / len(t) < 0.6


def clean_text(s: str) -> str:
    lines = [ln.strip() for ln in (s or "").splitlines()]
    kept = []
    for ln in lines:
        if not ln:
            continue
        if PAGE_RE.match(ln):
            continue
        if BOILER_RE.search(ln) and len(ln) < 150:
            continue
        if ln in NAV:
            continue
        if _is_nav_line(ln):
            continue
        kept.append(ln)
    t = "\n".join(kept)
    # 中文之间因为 PDF 折行产生的硬换行：直接接上
    t = re.sub(r"(?<=[\u4e00-\u9fff])\n(?=[\u4e00-\u9fff])", "", t)
    t = re.sub(r"(?<=[\u4e00-\u9fff])\n(?=[，。、；：）】])", "", t)
    # HTML 取文本时 join 出的「你 好」这种汉字间空格
    t = re.sub(r"(?<=[\u4e00-\u9fff])[ \t]+(?=[\u4e00-\u9fff])", "", t)
    t = re.sub(r"[ \t]+(?=[，。、；：）】”])", "", t)
    t = re.sub(r"(?<=[（【“])[ \t]+", "", t)
    t = _fix_broken_numbers(t)
    return t.strip()


def clean_table(rows) -> list[list[str]]:
    out = []
    for row in rows or []:
        cells = [_norm((c or "").replace("\n", " ")) for c in row]
        if any(cells):
            out.append(cells)
    return out


def clean_blocks(blocks: list[dict]) -> tuple[list[dict], dict]:
    """输入 parser 的 dict 列表，返回 (清洗后的 blocks, 计数)"""
    out, seen = [], set()
    stat = {"in": len(blocks), "out": 0, "drop_text": 0, "drop_table": 0}
    for b in blocks:
        kind = b.get("kind")
        if kind == "table":
            rows = clean_table(b.get("rows"))
            if not rows:
                stat["drop_table"] += 1
                continue
            out.append({**b, "rows": rows})
            continue
        t = clean_text(b.get("text", ""))
        if len(t) < 5 or t in seen or _is_garbage(t) or len(t) > 20000:
            stat["drop_text"] += 1  # 超长块基本都是把 PDF 二进制/JS 当正文了
            continue
        tp = b.get("title_path") or None
        if tp and _is_garbage(tp):
            tp = None
        seen.add(t)
        out.append({**b, "text": t, "title_path": tp})
    stat["out"] = len(out)
    return out, stat
