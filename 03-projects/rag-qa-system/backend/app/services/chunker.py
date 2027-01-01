"""切块：cleaned blocks → chunks。

规则（对齐 03-技术方案）：
- table 块：一行 = 一个 chunk，表头当字段名拼进去；text 块攒到 240–400 字再切，相邻块重叠 40 字
- 每个 chunk 带 学校/年份/文档类型/title_path/page；content 前面拼上上下文前缀
- 太长的一段（>400）按句号/分号切；title_path 变化就起新块
"""
from __future__ import annotations

import re
from dataclasses import dataclass, asdict

TARGET = 400    # 攒到多少字切
MIN = 240
OVERLAP = 40

_YEAR = re.compile(r"(20\d{2})")
_DOCTYPE = [
    ("分数线", ("分数线", "复试基本", "初试成绩", "成绩基本", "复试线")),
    ("专业目录", ("专业目录", "招生目录", "招生专业")),
    ("简章", ("简章", "章程")),
    ("拟录取", ("拟录取", "录取名单")),
    ("招生计划", ("招生计划", "招生人数")),
]


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    school: str
    year: str
    doc_type: str
    kind: str
    content: str
    title_path: str
    page: int | None
    chars: int

    def to_dict(self):
        return asdict(self)


def guess_meta(school: str, filename: str) -> tuple[str, str]:
    """从文件名猜 年份 / 文档类型"""
    y = _YEAR.search(filename)
    year = y.group(1) if y else ""
    dt = "其他"
    for name, kws in _DOCTYPE:
        if any(k in filename for k in kws):
            dt = name
            break
    return year, dt


def _split_long(text: str, size: int = TARGET) -> list[str]:
    """按句号/分号切到 < size 一段"""
    if len(text) <= size:
        return [text]
    parts = re.split(r"(?<=[。；！？])", text)
    out, buf = [], ""
    for p in parts:
        if len(buf) + len(p) > size and buf:
            out.append(buf)
            buf = p
        else:
            buf += p
    if buf:
        out.append(buf)
    # 还是超长的硬切
    res = []
    for p in out:
        while len(p) > size * 1.5:
            res.append(p[:size])
            p = p[size:]
        res.append(p)
    return res


_NUM_ONLY = re.compile(r"[\d.,，%％\s]+")


def _split_header(rows: list[list[str]]) -> tuple[list[str], list[list[str]]]:
    """两行表头（合并单元格的 PDF 表）：第一行有空位、第二行是子列名。

    例：复旦 2025 分数线 PDF 第一行 ['代码及名称','初试成绩基本要求','','','备注']、
    第二行 ['','单科（满分=100）','单科（满分＞100）','总分','']。只认第一行的话
    后两列会叫「列3 / 列4」；两行合起来才有正名：子列名优先，空位借上层的名字。
    """
    top = rows[0]
    if len(rows) >= 3 and any(not c for c in top) and top[0]:
        sub = rows[1]
        cells = [c for c in sub if c]
        # 子列名：至少 2 个非空、没有纯数字格（数据行常有 55 / 90 / 350）、总长不长
        if (len(cells) >= 2 and sum(len(c) for c in cells) <= 40
                and all(not _NUM_ONLY.fullmatch(c) for c in cells)):
            names = []
            for i in range(max(len(top), len(sub))):
                names.append((sub[i] if i < len(sub) else "")
                             or (top[i] if i < len(top) else "") or f"列{i + 1}")
            return names, rows[2:]
    return top, rows[1:]


_NUM_CELL = re.compile(r"[\d./／—\-]+")
# 分数线表跨页后表头会丢（PDF 第二页直接从数据行开始）：按固定列序补名字
_LINE_COLS = ["学科门类", "专业", "政治", "外语", "业务课1", "业务课2", "总分"]


def _is_data_row(row: list[str]) -> bool:
    """一行里有 ≥3 个纯数字/斜杠格 → 这是数据行，不是表头。"""
    return sum(1 for c in row if _NUM_CELL.fullmatch((c or "").strip())) >= 3


def table_to_chunks(rows: list[list[str]], school, year, doc_type, title_path) -> list[str]:
    if not rows:
        return []
    if len(rows) == 1:
        return [" ".join(rows[0])]
    if _is_data_row(rows[0]):
        # 表头丢了就别把第一行数据当表头（会切出「工学[08]: 农学[09]」这种串行 chunk）
        n = len(rows[0])
        header = _LINE_COLS if (doc_type == "分数线" and n == len(_LINE_COLS)) else [f"列{i + 1}" for i in range(n)]
        body = rows
    else:
        header, body = _split_header(rows)
    out = []
    for r in body:
        pairs = []
        for i, cell in enumerate(r):
            if not cell:
                continue
            h = header[i] if i < len(header) and header[i] else f"列{i + 1}"
            pairs.append(f"{h}: {cell}")
        if pairs:
            out.append(" ; ".join(pairs))
    return out


def chunk_doc(school: str, filename: str, doc_id: str, blocks: list[dict]) -> list[Chunk]:
    year, doc_type = guess_meta(school, filename)
    chunks: list[Chunk] = []
    n = 0

    def add(kind: str, content: str, title_path: str, page):
        nonlocal n
        content = content.strip()
        if len(content) < 5:
            return
        n += 1
        chunks.append(Chunk(
            chunk_id=f"{doc_id}_{n:03d}", doc_id=doc_id,
            school=school, year=year, doc_type=doc_type,
            kind=kind, content=content, title_path=title_path or "",
            page=page, chars=len(content),
        ))

    buf: list[str] = []
    cur_title = ""
    cur_page = None

    def prefix():
        head = " ".join(x for x in (school, year, doc_type) if x)
        return f"【{head}】{('·' + cur_title + '·') if cur_title else ''}"

    def flush(keep_overlap: bool = True):
        nonlocal buf
        if not buf:
            return
        text = "".join(buf).strip()
        buf = []
        if len(text) < 5:
            return
        for part in _split_long(text):
            add("text", prefix() + part, cur_title, cur_page)
        if keep_overlap and len(text) > OVERLAP:
            buf = [text[-OVERLAP:]]

    for b in blocks:
        if b.get("kind") == "table":
            flush(keep_overlap=False)
            tp = (b.get("title_path") or cur_title or "")[:60]
            for row_text in table_to_chunks(b.get("rows") or [], school, year, doc_type, tp):
                if len(row_text) > TARGET * 2:      # 版式表格把整页塞进一个格子
                    for piece in _split_long(row_text):
                        add("table", prefix() + piece, tp, b.get("page"))
                else:
                    add("table", prefix() + row_text, tp, b.get("page"))
            continue

        tp = (b.get("title_path") or "").strip()[:60]
        if tp != cur_title:
            flush(keep_overlap=False)
            cur_title = tp
        if not buf:
            cur_page = b.get("page")   # 这段文字从哪一页开始的（出处区要显示页码）
        buf.append(b.get("text", ""))
        if sum(len(x) for x in buf) >= TARGET:
            flush()
    flush(keep_overlap=False)
    return chunks
