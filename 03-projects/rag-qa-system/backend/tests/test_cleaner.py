"""清洗：侧栏导航短行要删、正文句子不能误删。"""
from app.services.cleaner import _is_nav_line, clean_blocks, clean_text


def test_导航短行被删():
    assert _is_nav_line("心理健康教育中心") is True
    assert _is_nav_line("复旦大学主页") is True
    assert _is_nav_line("001马克思主义学院") is True
    assert _is_nav_line("招生简章硕士招生博士招生") is True


def test_正文不误删():
    assert _is_nav_line("一、报考条件") is False          # 有顿号
    assert _is_nav_line("0854 电子信息 50 75 300") is False  # 数字含量
    assert _is_nav_line("考生的初试成绩须达到学校划定的复试分数线。") is False
    assert _is_nav_line("本简章由研究生招生办公室负责解释，详见研招网。" * 2) is False  # 太长


def test_清洗后侧栏不会凑成假chunk():
    blocks = [{"kind": "text", "text": "\n".join(["复旦大学主页", "心理健康教育中心", "学生就业信息网",
                                                  "001马克思主义学院", "002经济学院"]), "title_path": None}]
    out, st = clean_blocks(blocks)
    assert out == [] and st["drop_text"] == 1


def test_正文里夹着导航行只删那一行():
    t = clean_text("复旦大学 2025 年硕士研究生招生考试\n心理健康教育中心\n复试分数线 300 分。")
    assert "心理健康教育中心" not in t
    assert "复试分数线 300 分" in t
