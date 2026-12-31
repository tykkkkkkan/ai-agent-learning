"""查询理解（slots）：学校 / 年份 / 学位 / 专业 四个槽位。"""
import sys, os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.slots import clarify, default_year, extract, find_school, to_display  # noqa: E402


def test_全称和简称都能认():
    assert find_school("复旦大学 2025 年计算机专硕复试线")[0] == "复旦大学"
    assert find_school("复旦 2025 计算机")[0] == "复旦大学"
    assert find_school("华科 2025 计算机")[0] == "华中科技大学"
    assert find_school("深圳大学 2025 计算机")[0] == "深圳大学"
    assert find_school("2025 年计算机专硕复试线是多少")[0] == ""


def test_四槽位():
    s = extract("复旦大学 2025 年计算机专硕复试线是多少？")
    assert s["school"] == "复旦大学" and s["year"] == "2025"
    assert s["degree"] == "专硕" and s["major"] == "计算机"


def test_专业对齐目录里的专业名():
    s = extract("浙江大学 2025 年软件工程专硕复试线是多少？")
    assert s["major"] == "软件工程"
    assert extract("复旦大学 2025 年计算机科学技术学院 085400 电子信息（专硕）招多少人？")["major"] == "电子信息"


def test_专业代码():
    assert extract("复旦大学 2025 年 085400 电子信息专硕招多少")["code"] == "085400"
    assert extract("复旦大学 2025 年 0854 电子信息复试线")["code"] == "0854"


def test_缺年份按最新年份并标记():
    s = extract("复旦计算机专硕复试线是多少？")
    assert s["year_defaulted"] is True
    assert s["year"] == default_year("复旦大学")


def test_缺学校反问():
    s = extract("2025 年计算机专硕复试线是多少？")
    need, say = clarify(s, "2025 年计算机专硕复试线是多少？")
    assert need == "school" and "哪所学校" in say


def test_缺专业反问():
    q = "复旦大学 2025 年复试线是多少？"
    s = extract(q)
    need, say = clarify(s, q)
    assert need == "major" and "哪个专业" in say


def test_都说全了就不用反问():
    q = "复旦大学 2025 年计算机专硕复试线是多少？"
    assert clarify(extract(q), q) == ("", "")


def test_识别结果行():
    d = to_display({"year": "2025", "school": "复旦大学", "major": "计算机", "degree": "专硕",
                    "year_defaulted": True})
    assert d["major"] == "计算机（专硕）" and d["year_defaulted"] is True
    assert to_display({}) == {"year": "未指定", "school": "未指定", "major": "未指定",
                              "year_defaulted": False}
