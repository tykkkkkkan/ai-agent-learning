"""普通院校（936 减去 985/211 115 所）：每校 Bing 搜一次，拿 1–2 份基础文档。

输入：data/all_schools.json
输出：data/raw/<学校>/ + data/collect_links_others.json
"""
import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
OUT = r"D:/01-项目/rag-knowledge-qa/data/collect_links_others.json"


def norm(n):
    return re.sub(r"[\s（）()]", "", n)


def load_known():
    names = set()
    p = r"D:/01-项目/rag-knowledge-qa/data"
    # 985：collect.SCHOOLS
    import collect as C
    names |= {norm(k) for k in C.SCHOOLS}
    # 211
    for k in json.load(open(os.path.join(p, "211_domains.json"), encoding="utf-8")):
        names.add(norm(k))
    return names


def bing(q):
    r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
    soup = BeautifulSoup(r.text, "lxml")
    return [(a.get_text(" ", strip=True), a.get("href", "")) for a in soup.select("h2 a")]


def work(row):
    name = row["name"]
    try:
        cand = bing(f"{name} 2025 硕士研究生 招生简章")
        hits = []
        for t, u in cand:
            if not u.startswith("http"):
                continue
            host = urllib.parse.urlparse(u).netloc
            if not host.endswith(".edu.cn"):
                continue
            if not any(k in t for k in ("招生", "简章", "目录", "分数", "复试")):
                continue
            hits.append({"title": t[:100], "url": u})
            if len(hits) >= 2:
                break
        return name, hits
    except Exception as e:
        return name, [{"err": str(e)[:60]}]


def main():
    rows = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/all_schools.json", encoding="utf-8"))
    known = load_known()
    others = [r for r in rows if norm(r["name"]) not in known]
    print("普通院校数:", len(others))
    res = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for i, (name, hits) in enumerate(ex.map(work, others)):
            res[name] = hits
            if i % 50 == 0:
                print(i, name, len(hits))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("hit schools:", sum(1 for v in res.values() if v and "url" in v[0]))

    # 下载
    import collect as C
    n_dl = 0
    for name, hits in res.items():
        good = [h for h in hits if "url" in h]
        if good:
            n_dl += C.download(name, good)
    print("downloaded", n_dl)


if __name__ == "__main__":
    main()
