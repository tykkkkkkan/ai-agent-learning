"""HTML 表格合并格展开：rowspan / colspan 不展开会让整行列名左移。"""
from bs4 import BeautifulSoup

from app.services.parser import _grid_rows


def test_rowspan_向下填同值():
    html = """
    <table>
      <tr><th>基层单位</th><th>学位类别</th><th>分数线</th><th>分方向招生计划</th></tr>
      <tr><td rowspan="2">031电气系</td><td>学术学位</td><td>384</td><td>15</td></tr>
      <tr><td>专业学位</td><td>355</td><td>28</td></tr>
      <tr><td>专业学位</td><td rowspan="2">085801</td><td>12</td></tr>
    </table>
    """
    rows = _grid_rows(BeautifulSoup(html, "lxml").find("table"))
    assert rows[1] == ["031电气系", "学术学位", "384", "15"]
    assert rows[2] == ["031电气系", "专业学位", "355", "28"]
    assert rows[3] == ["专业学位", "085801", "12", ""]


def test_colspan_向右填同值():
    html = """
    <table>
      <tr><th>学院</th><th>专业代码</th><th colspan="3">复试分数线</th></tr>
      <tr><td>总分</td><td>政治</td><td>外语</td></tr>
      <tr><td>计算机学院</td><td>085404</td><td>260</td><td>34</td><td>34</td></tr>
    </table>
    """
    rows = _grid_rows(BeautifulSoup(html, "lxml").find("table"))
    assert rows[0] == ["学院", "专业代码", "复试分数线", "复试分数线", "复试分数线"]
    assert rows[2] == ["计算机学院", "085404", "260", "34", "34"]
