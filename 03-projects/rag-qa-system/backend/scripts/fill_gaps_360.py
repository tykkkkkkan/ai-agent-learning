"""缺口补收（360 搜索）：985+211 缺 2025 文档的学校 -> 搜「校名 2025 复试分数线 / 拟录取名单」，下载前 3 条。

360 结果链接是 so.com/link?m=... 跳转，requests 跟着跳到真实页面即可。
"""
import json
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

import collect as C

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
COV = r"D:/01-项目/rag-knowledge-qa/data/coverage.json"
QS = ["{s} {y} 硕士研究生复试分数线", "{s} {y} 硕士研究生拟录取名单"]


def so_search(q):
    r = requests.get("https://www.so.com/s?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
    soup = BeautifulSoup(r.text, "lxml")
    out = []
    for a in soup.select("h3 a"):
        u = a.get("href", "")
        t = a.get_text(" ", strip=True)
        if not u.startswith("http"):
            continue
        if any(x in u for x in ("wenku.so.com", "image.so.com", "ai.so.com", "tv.so.com")):
            continue
        if any(x in t for x in ("视频", "图片", "文库", "大全-")):
            continue
        out.append((t, u))
    return out


def main():
    cov = json.load(open(COV, encoding="utf-8"))
    d211 = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/211_domains.json", encoding="utf-8"))
    d985 = ["北京大学", "清华大学", "中国人民大学", "北京航空航天大学", "北京理工大学", "中国农业大学",
            "北京师范大学", "中央民族大学", "南开大学", "天津大学", "重庆大学", "大连理工大学", "东北大学",
            "吉林大学", "哈尔滨工业大学", "复旦大学", "同济大学", "上海交通大学", "华东师范大学", "南京大学",
            "东南大学", "浙江大学", "中国科学技术大学", "厦门大学", "山东大学", "中国海洋大学", "武汉大学",
            "华中科技大学", "中南大学", "湖南大学", "国防科技大学", "中山大学", "华南理工大学", "四川大学",
            "电子科技大学", "西安交通大学", "西北工业大学", "西北农林科技大学", "兰州大学"]
    targets = [n for n in (d985 + list(d211)) if n in cov and not cov[n].get("2025")]
    print("targets", len(targets))

    total = 0
    for s in targets:
        docs = {}
        for tmpl in QS:
            try:
                for t, u in so_search(tmpl.format(s=s, y=2025))[:3]:
                    docs.setdefault(u, t[:110])
            except Exception as e:
                print("ERR", s, str(e)[:40])
            time.sleep(1.2)
        if docs:
            n = C.download(s, [{"title": t, "url": u} for u, t in docs.items()])
            total += n
            print("OK", s, len(docs), "下载", n)
        else:
            print("NOHIT", s)
    print("total downloaded", total)


if __name__ == "__main__":
    main()
