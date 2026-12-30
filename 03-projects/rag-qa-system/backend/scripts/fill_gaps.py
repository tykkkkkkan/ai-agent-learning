"""补缺：对 data/raw 里 0 文件的学校，用 360 搜「校名 2025 复试分数线 / 拟录取名单」，下载前 3 条。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/fill_gaps.py
    PYTHONPATH= ... fill_gaps.py --year 2024

360 的结果是 so.com/link?m=... 跳转，requests 跟着跳到真实页即可。
"""
import argparse
import os
import re
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

from collect import RAW, download

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
QS = ["{s} {y} 硕士研究生复试分数线", "{s} {y} 硕士研究生拟录取名单"]


def so_search(q):
    try:
        r = requests.get("https://www.so.com/s?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
        soup = BeautifulSoup(r.text, "lxml")
        out = []
        for a in soup.select("h3 a"):
            u, t = a.get("href", ""), a.get_text(" ", strip=True)
            if not u.startswith("http"):
                continue
            if any(x in u for x in ("wenku.so.com", "image.so.com", "ai.so.com", "tv.so.com")):
                continue
            if any(x in t for x in ("视频", "图片", "文库")):
                continue
            out.append((t, u))
        return out[:3]
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--year", default="2025")
    args = ap.parse_args()

    targets = [d for d in os.listdir(RAW)
               if os.path.isdir(os.path.join(RAW, d)) and not os.listdir(os.path.join(RAW, d))]
    print("targets", len(targets))
    total = 0
    for s in targets:
        docs = {}
        for tmpl in QS:
            for t, u in so_search(tmpl.format(s=s, y=args.year)):
                docs.setdefault(u, t[:110])
            time.sleep(1.2)
        if docs:
            n = download(s, [{"title": t, "url": u} for u, t in docs.items()])
            total += n
            print("OK", s, len(docs), "下载", n)
        else:
            print("NOHIT", s)
    print("total downloaded", total)


if __name__ == "__main__":
    main()
