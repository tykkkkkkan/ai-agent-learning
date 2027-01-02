"""切块：两行表头合并（复旦分数线那种合并单元格的 PDF 表）。"""
from app.services.chunker import _split_header, chunk_doc, table_to_chunks

# 复旦 2025 分数线 PDF 的表头（两行、带合并单元格）
FUDAN_ROWS = [
    ["代码及名称", "初试成绩基本要求", "", "", "备注"],
    ["", "单科（满分=100）", "单科（满分＞100）", "总分", ""],
    ["0854 电子信息", "50", "75", "300", ""],
    ["0855 机械", "50", "75", "340", ""],
]


def test_两行表头取到子列名():
    names, body = _split_header(FUDAN_ROWS)
    assert names[:4] == ["代码及名称", "单科（满分=100）", "单科（满分＞100）", "总分"]
    assert len(body) == 2 and body[0][0] == "0854 电子信息"


def test_切出来不再有列3列4():
    rows = table_to_chunks(FUDAN_ROWS, "复旦大学", "2025", "分数线", "")
    assert rows == [
        "代码及名称: 0854 电子信息 ; 单科（满分=100）: 50 ; 单科（满分＞100）: 75 ; 总分: 300",
        "代码及名称: 0855 机械 ; 单科（满分=100）: 50 ; 单科（满分＞100）: 75 ; 总分: 340",
    ]


def test_普通单行表头不动():
    rows = [["专业代码", "专业名称", "招生人数"], ["085400", "电子信息", "305"]]
    names, body = _split_header(rows)
    assert names == ["专业代码", "专业名称", "招生人数"]
    assert body == [["085400", "电子信息", "305"]]
    assert table_to_chunks(rows, "x", "2025", "专业目录", "") == ["专业代码: 085400 ; 专业名称: 电子信息 ; 招生人数: 305"]


def test_数据行不会被误当表头():
    rows = [["序号", "学院", "代码", ""], ["001", "哲学学院", "010101", "全日制"], ["002", "经济学院", "020101", "全日制"]]
    names, body = _split_header(rows)
    # 第二行是数据行（含纯数字格）→ 只认第一行当表头（空的列名在 table_to_chunks 里兜底成「列4」）
    assert names == ["序号", "学院", "代码", ""]
    assert len(body) == 2


def test_colspan展开后的表头仍能拼对():
    # 解析器按 colspan 把「复试分数线」复制成 5 份之后，表头拼法要跟着认出来
    rows = [
        ["学院", "专业代码", "专业名称", "复试分数线", "复试分数线", "复试分数线"],
        ["总分", "政治", "外语"],
        ["计算机学院", "085404", "计算机技术", "260", "34", "34"],
    ]
    names, body = _split_header(rows)
    assert names == ["学院", "专业代码", "专业名称", "总分", "政治", "外语"]
    assert len(body) == 1


def test_横向合并表头按top加sub拼():
    # 上海大学 2025 分数线：第一行最后一格横跨 5 列，第二行才是子列名
    rows = [
        ["学院", "专业代码", "专业名称", "复试分数线"],
        ["总分", "政治 / 管理类联考", "外语", "业务课1", "业务课2"],
        ["计算机工程与科学学院（009）", "085404", "计算机技术", "260", "34", "34", "51", "51"],
    ]
    names, body = _split_header(rows)
    assert names == ["学院", "专业代码", "专业名称", "总分", "政治 / 管理类联考", "外语", "业务课1", "业务课2"]
    assert len(body) == 1
    out = table_to_chunks(rows, "上海大学", "2025", "分数线", "")
    assert "学院: 计算机工程与科学学院（009）" in out[0] and "总分: 260" in out[0]


def test_跨页表头丢了按列序补名():
    # 上海交大 2024/2025 分数线 PDF 第二页：直接就是数据行，没有表头
    rows = [
        ["工学\n[08]", "建筑[0851]、电子信息[0854]、机械[0855]", "50", "45", "65", "65", "300"],
        ["农学\n[09]", "园艺学[0902]、兽医学[0906]", "50", "45", "80", "80", "300"],
    ]
    out = table_to_chunks(rows, "上海交通大学", "2025", "分数线", "")
    assert out[0].startswith("学科门类: 工学") and "总分: 300" in out[0] and "专业: 建筑[0851]" in out[0]
    assert len(out) == 2


def test_表格块一行一个chunk():
    blocks = [{"kind": "table", "rows": FUDAN_ROWS, "page": 2, "title_path": "初试成绩基本要求"}]
    chunks = chunk_doc("复旦大学", "复旦大学2025年硕士研究生招生考试考生进入复试的初试成绩基本要求.pdf",
                       "abc123", blocks)
    assert len(chunks) == 2
    assert all("0854" in c.content or "0855" in c.content for c in chunks)
    assert chunks[0].chunk_id == "abc123_001" and chunks[0].page == 2
    assert chunks[0].doc_type == "分数线" and chunks[0].year == "2025"
