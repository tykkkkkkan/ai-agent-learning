"""文档解析：把 PDF / HTML / JSON 统一成 blocks。

Block = {kind: text|table, text, rows, page, title_path}
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path

import pdfplumber
from bs4 import BeautifulSoup

_SKIP_TAGS = ("script", "style", "noscript", "nav", "footer", "header")


@dataclass
class Block:
    kind: str                      # "text" | "table"
    text: str = ""
    rows: list[list[str]] = field(default_factory=list)
    page: int | None = None
    title_path: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)


def _clean_text(s: str) -> str:
    s = (s or "").replace("\xa0", " ").replace("\u3000", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


# ---------------- HTML ----------------

def _grid_rows(table) -> list[list[str]]:
    """把 HTML 表按 rowspan / colspan 展开成矩形。

    电院的分数线表就是这种：一个系的「分数线」格 rowspan=3 只写在第 1 行，
    后两行直接少一列 —— 不展开的话整行列名会左移（「分数线」列跑到「研究方向」上去）。
    """
    data: list[dict[int, str]] = []
    carry: dict[tuple[int, int], str] = {}
    width = 0
    for r, tr in enumerate(table.find_all("tr")):
        d: dict[int, str] = {}
        c = 0
        for td in tr.find_all(["td", "th"]):
            while (r, c) in carry:
                d[c] = carry.pop((r, c))
                c += 1
            text = _clean_text(td.get_text(" ", strip=True))
            try:
                rs = max(1, int(td.get("rowspan") or 1))
            except ValueError:
                rs = 1
            try:
                cs = max(1, int(td.get("colspan") or 1))
            except ValueError:
                cs = 1
            for dc in range(cs):
                d[c + dc] = text
                for dr in range(1, rs):
                    carry[(r + dr, c + dc)] = text
            c += cs
        while (r, c) in carry:
            d[c] = carry.pop((r, c))
            c += 1
        if d:
            width = max(width, max(d) + 1)
        data.append(d)
    rows = [[d.get(i, "") for i in range(width)] for d in data]
    return [r for r in rows if any(r)]


def parse_html(path: str | Path) -> list[Block]:
    html = Path(path).read_text(encoding="utf-8", errors="ignore")
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(list(_SKIP_TAGS)):
        tag.decompose()
    root = soup.body or soup

    blocks: list[Block] = []
    heads: list[tuple[int, str]] = []          # 标题栈 (level, text)

    def path_str() -> str | None:
        return " > ".join(t for _, t in heads) or None

    for el in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "table", "p", "li"]):
        if el.name == "table":
            rows = _grid_rows(el)
            if rows:
                blocks.append(Block("table", rows=rows, title_path=path_str()))
            continue

        if el.find_parent("table"):              # 表格里的文字不重复收
            continue
        if el.name == "li" and el.find("p"):     # p 已被收过，li 不重复
            continue
        text = _clean_text(el.get_text(" ", strip=True))
        if not text:
            continue
        if el.name.startswith("h"):
            lvl = int(el.name[1])
            heads = [h for h in heads if h[0] < lvl] + [(lvl, text)]
            blocks.append(Block("text", text=text, title_path=path_str()))
        else:
            blocks.append(Block("text", text=text, title_path=path_str()))

    # 兜底：很多学校页面不用 p 标签，直接 div + 文本
    # 注意：只要收到过表格块就别兜底，否则会把整张表压成一坨纯文本（上大分数线就是这么被压坏的）
    if not any(b.kind == "table" for b in blocks) and len(blocks) < 3:
        txt = _clean_text(root.get_text("\n", strip=True))
        if txt:
            blocks = [Block("text", text=txt)]
    return blocks


# ---------------- PDF ----------------

def parse_pdf(path: str | Path) -> list[Block]:
    out: list[Block] = []
    with pdfplumber.open(str(path)) as pdf:
        for i, page in enumerate(pdf.pages, 1):
            txt = _clean_text(page.extract_text() or "")
            if txt:
                out.append(Block("text", text=txt, page=i))
            for tb in page.extract_tables():
                rows = [[_clean_text(c or "") for c in row] for row in tb]
                rows = [r for r in rows if any(r)]
                if rows:
                    out.append(Block("table", rows=rows, page=i))
    return out


# ---------------- 复旦 data.js（var xxx = {...};） ----------------

def parse_fudan_js(path: str | Path) -> list[Block]:
    raw = Path(path).read_text(encoding="utf-8", errors="ignore")
    i = raw.find("mainData")
    if i < 0:
        return []
    i = raw.index("=", i) + 1
    data, _ = json.JSONDecoder().raw_decode(raw[i:].lstrip())
    blocks: list[Block] = []
    for k, rows in data.items():
        for org in rows:
            yxmc = org.get("yxmc", "")
            for zy in org.get("exportZsmlYxZys", []):
                rows_t = [[
                    "院校", "院系", "专业代码", "专业名称", "学位类别", "招生人数", "考试科目", "研究方向", "学习方式", "备注",
                ], [
                    "复旦大学", yxmc, zy.get("zydm", ""), zy.get("zymc", ""),
                    "学硕" if zy.get("xwlb") == "1" else "专硕",
                    zy.get("zsrs", ""), zy.get("kskm", ""),
                    "；".join(f.get("fxmc", "") for f in zy.get("exportZsmlYxZyYjfxs", [])),
                    "；".join(sorted({f.get("xxfs", "") for f in zy.get("exportZsmlYxZyYjfxs", [])})),
                    re.sub(r"\s+", " ", zy.get("zsbz", ""))[:200],
                ]]
                blocks.append(Block("table", rows=rows_t, title_path=f"{yxmc} > {zy.get('zymc','')}"))
    return blocks


# ---------------- 统一入口 ----------------

def parse_any(path: str | Path) -> list[Block]:
    p = Path(path)
    suf = p.suffix.lower()
    if suf == ".pdf":
        return parse_pdf(p)
    if suf in (".html", ".htm"):
        return parse_html(p)
    if suf == ".js":
        return parse_fudan_js(p)
    raise ValueError(f"不支持的格式: {suf}")
