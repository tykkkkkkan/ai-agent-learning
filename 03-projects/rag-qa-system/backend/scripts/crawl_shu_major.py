"""上海大学研究生招生目录（gmis.shu.edu.cn）明细页爬取。

MajorList.php-Year={year}&Type={XS|QRZZS|FQZS}.htm 是索引（每个专业一个 ShowMajor.php-ID=xxx.htm），
明细页里有研究方向 / 考试科目 / 拟招人数。输出每年一份 HTML。
用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/crawl_shu_major.py
"""
import html
import re
import time

import requests
import urllib3

urllib3.disable_warnings()
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
BASE = "http://gmis.shu.edu.cn/ZSJZ/SS/{year}/"
OUT = r"D:/01-项目/rag-knowledge-qa/data/raw/上海大学/{year}_硕士研究生招生专业目录明细_上海大学_官网目录.html"
TYPES = {"XS": "学术学位", "QRZZS": "全日制专业学位", "FQZS": "非全日制专业学位"}


def clean(h: str) -> str:
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", h)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def main():
    for year in ["2024", "2025", "2026"]:
        base = BASE.format(year=year)
        rows = []
        for tp, label in TYPES.items():
            try:
                idx = requests.get(base + f"MajorList.php-Year={year}&Type={tp}.htm", timeout=30,
                                  headers=HDR)
                idx.encoding = idx.apparent_encoding or idx.encoding
            except Exception as e:
                print(year, tp, "idx ERR", str(e)[:60])
                continue
            items = re.findall(r'href=["\'](ShowMajor\.php-ID=(\d+)\.htm)["\'][^>]*>([^<]+)', idx.text)
            print(year, tp, "专业数", len(items), flush=True)
            for href, mid, name in items:
                try:
                    r = requests.get(base + href, timeout=30, headers=HDR)
                    r.encoding = r.apparent_encoding or r.encoding
                    body = clean(r.text)
                except Exception as e:
                    continue
                if len(body) > 60:
                    rows.append((label, name.strip(), mid, body[:2500]))
                time.sleep(0.05)
        pages = ["<html><head><meta charset='utf-8'></head><body>",
                 f"<h1>上海大学 {year} 年硕士研究生招生专业目录（官网明细页导出）</h1>"]
        for label, name, mid, body in rows:
            pages.append(f"<p>学位类型: {label} ; 专业: {name} ; 内容: {body}</p>")
        pages.append("</body></html>")
        path = OUT.format(year=year)
        open(path, "w", encoding="utf-8").write("\n".join(pages))
        print("写出", path, len(rows), "条", flush=True)


if __name__ == "__main__":
    main()
