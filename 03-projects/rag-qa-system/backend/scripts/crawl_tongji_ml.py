"""同济大学硕士招生专业目录（yzbm.tongji.edu.cn 在线目录书）→ 每年一份 HTML。

目录书是 ztree 前端，接口是两段：
  /zsml/sszsml/zsmlZy/{year}/{学院码}                → 该院专业列表
  /zsml/sszsml/zsmlYjfx/{year}/{学院码}/{专业码}?ksfs=21 → 该专业方向 / 初试科目 / 复试科目
用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/crawl_tongji_ml.py
"""
import html
import re
import time

import requests

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124",
       "Referer": "https://yzbm.tongji.edu.cn/zsml/sszsml/index/2025"}
BASE = "https://yzbm.tongji.edu.cn/zsml/sszsml"
YEARS = ["2024", "2025", "2026"]
COLS = ["010", "020", "030", "040", "050", "060", "080", "090", "101", "102", "103", "104",
        "110", "114", "120", "150", "160", "170", "180", "190", "200", "210", "230", "240",
        "250", "260", "270", "290", "300", "310", "320", "330", "360", "900"]
OUT = r"D:/01-项目/rag-knowledge-qa/data/raw/同济大学/{year}_硕士研究生招生专业目录_同济大学_官网目录.html"

_s = requests.Session()
_s.headers.update(HDR)


def text_of(h: str) -> str:
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", h)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def main():
    for year in YEARS:
        rows = []
        for col in COLS:
            try:
                r = _s.get(f"{BASE}/zsmlZy/{year}/{col}", timeout=30)
                r.encoding = r.apparent_encoding or r.encoding
            except Exception as e:
                print(year, col, "ERR", str(e)[:60])
                continue
            majors = sorted(set(re.findall(rf"zsmlYjfx/{year}/{col}/(\d{{4,6}})", r.text))
                            | set(re.findall(r">\s*(\d{6})\s*<", r.text)))
            if not majors:
                continue
            for zy in majors:
                try:
                    r2 = _s.get(f"{BASE}/zsmlYjfx/{year}/{col}/{zy}?ksfs=21", timeout=30)
                    r2.encoding = r2.apparent_encoding or r2.encoding
                    body = text_of(r2.text)
                except Exception as e:
                    print(year, col, zy, "ERR", str(e)[:50])
                    continue
                body = body.replace("招生目录", "", 1).strip()
                if len(body) > 40:
                    rows.append((col, zy, body[:3000]))
                time.sleep(0.1)
            print(year, col, "majors", len(majors), flush=True)
        pages = ["<html><head><meta charset='utf-8'></head><body>",
                 f"<h1>同济大学 {year} 年硕士研究生招生专业目录（官网目录书导出）</h1>"]
        for col, zy, body in rows:
            pages.append(f"<p>学院代码: {col} ; 专业代码: {zy} ; 内容: {body}</p>")
        pages.append("</body></html>")
        path = OUT.format(year=year)
        open(path, "w", encoding="utf-8").write("\n".join(pages))
        print("写出", path, len(rows), "个专业")


if __name__ == "__main__":
    main()
