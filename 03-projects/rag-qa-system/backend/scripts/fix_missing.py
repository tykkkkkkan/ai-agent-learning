"""补齐空目录学校（985 剩 16 + 211 剩 27）：用 Bing 搜「校名 + 关键词」，只认本校域名的链接，下载。

输入：data/raw/ 下 0 文件的学校目录
输出：下载到 data/raw/<学校>/
"""
import json
import os
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

import collect as C

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
KWS = ("2025 复试分数线", "2025 硕士研究生招生专业目录", "2025 硕士研究生招生简章", "2025 拟录取名单", "2024 复试分数线")

# 学校 -> 主域名
DOMAINS = {}
for k, v in C.SCHOOLS.items():
    DOMAINS[k] = urllib.parse.urlparse(v).netloc.split(".")[-3] + "." + urllib.parse.urlparse(v).netloc.split(".")[-2] + "." + urllib.parse.urlparse(v).netloc.split(".")[-1]
_211 = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/211_domains.json", encoding="utf-8"))
for k, v in _211.items():
    if v:
        DOMAINS[k] = urllib.parse.urlparse(v).netloc.split(".")[-3] + "." + urllib.parse.urlparse(v).netloc.split(".")[-2] + "." + urllib.parse.urlparse(v).netloc.split(".")[-1]


def on_domain(url, school):
    dom = DOMAINS.get(school, "")
    host = urllib.parse.urlparse(url).netloc
    return host.endswith(dom) if dom else False


def bing(q):
    r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
    soup = BeautifulSoup(r.text, "lxml")
    return [(a.get_text(" ", strip=True), a.get("href", "")) for a in soup.select("h2 a")]


def main():
    targets = [d for d in os.listdir(RAW) if os.path.isdir(os.path.join(RAW, d)) and not os.listdir(os.path.join(RAW, d))]
    print("targets", len(targets), targets)
    for school in targets:
        if school not in DOMAINS:
            print("skip(no domain)", school)
            continue
        urls = {}
        for kw in KWS:
            try:
                for t, u in bing(f"{school} {kw}"):
                    if u.startswith("http") and on_domain(u, school):
                        urls.setdefault(u, t[:110])
            except Exception as e:
                print("bing err", school, str(e)[:40])
        if not urls:
            print("NOHIT", school)
            continue
        n = C.download(school, [{"title": t, "url": u} for u, t in urls.items()])
        print("OK", school, "links", len(urls), "下载", n)


if __name__ == "__main__":
    main()
