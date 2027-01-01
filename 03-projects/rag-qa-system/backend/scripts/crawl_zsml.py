"""研究生招生「在线目录书」（ztree 那套：同济 / 华东师大 等）通用爬虫。

页面是前端树，数据接口两段：
  {base}/zsmlZy/{year}/{学院码}                → 该院专业列表
  {base}/zsmlYjfx/{year}/{学院码}/{专业码}?ksfs=21 → 方向 / 初试科目 / 复试科目
用法：
  python crawl_zsml.py --school 华东师范大学 \
      --index https://yjszs-ks.ecnu.edu.cn/zsml/sszsml/index/{year} \
      --base https://yjszs-ks.ecnu.edu.cn --years 2024 2025 2026
"""
import argparse
import html
import re
import time

import requests
from playwright.sync_api import sync_playwright

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
OUT = r"D:/01-项目/rag-knowledge-qa/data/raw/{school}/{year}_硕士研究生招生专业目录_{school}_在线目录.html"


def text_of(h: str) -> str:
    t = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", h)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def college_codes(pg, url: str) -> list[str]:
    pg.goto(url, wait_until="domcontentloaded", timeout=60000)
    pg.wait_for_timeout(4000)
    body = pg.inner_text("body")
    return sorted(set(re.findall(r"(?m)^\s*(\d{3})\s+\S", body)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", required=True)
    ap.add_argument("--index", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--years", nargs="+", required=True)
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update(HDR)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)
        pg = b.new_page()
        for year in args.years:
            cols = college_codes(pg, args.index.format(year=year))
            print(year, "学院数", len(cols), cols[:6], flush=True)
            rows = []
            for col in cols:
                try:
                    r = s.get(f"{args.base}/zsml/sszsml/zsmlZy/{year}/{col}", timeout=30)
                    r.encoding = r.apparent_encoding or r.encoding
                except Exception as e:
                    print(year, col, "ERR", str(e)[:50])
                    continue
                majors = sorted(set(re.findall(rf"zsmlYjfx/{year}/{col}/(\d{{4,6}})", r.text))
                                | set(re.findall(r">\s*(\d{6})\s*<", r.text)))
                for zy in majors:
                    try:
                        r2 = s.get(f"{args.base}/zsml/sszsml/zsmlYjfx/{year}/{col}/{zy}?ksfs=21", timeout=30)
                        r2.encoding = r2.apparent_encoding or r2.encoding
                        body = text_of(r2.text).replace("招生目录", "", 1).strip()
                    except Exception:
                        continue
                    if len(body) > 40:
                        rows.append((col, zy, body[:3000]))
                    time.sleep(0.08)
            pages = ["<html><head><meta charset='utf-8'></head><body>",
                     f"<h1>{args.school} {year} 年硕士研究生招生专业目录（官网目录书导出）</h1>"]
            for col, zy, body in rows:
                pages.append(f"<p>学院代码: {col} ; 专业代码: {zy} ; 内容: {body}</p>")
            pages.append("</body></html>")
            path = OUT.format(school=args.school, year=year)
            open(path, "w", encoding="utf-8").write("\n".join(pages))
            print("写出", path, len(rows), "个专业", flush=True)
        b.close()


if __name__ == "__main__":
    main()
