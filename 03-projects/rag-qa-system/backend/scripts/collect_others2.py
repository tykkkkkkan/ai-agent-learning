"""普通院校（821 所）第二轮：Bing 搜「XX 研究生招生网」→ 找到官网 → 轻量扫（首页 + 2 个列表页）→ 抓 1-8 份文档。

输出：data/collect_links_others2.json，文件进 data/raw/<学校>/
"""
import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

import collect as C

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
OUT = r"D:/01-项目/rag-knowledge-qa/data/collect_links_others2.json"
YEARS = ("2024", "2025", "2026")
DOC_KEYS = ("分数线", "复试", "专业目录", "招生简章", "简章", "拟录取", "招生计划", "招生章程")


def norm(n):
    return re.sub(r"[\s（）()]", "", n)


def known_names():
    names = {norm(k) for k in C.SCHOOLS}
    for k in json.load(open(r"D:/01-项目/rag-knowledge-qa/data/211_domains.json", encoding="utf-8")):
        names.add(norm(k))
    return names


def bing_site(name):
    q = f"{name} 研究生招生网"
    try:
        r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("h2 a"):
            u = a.get("href", "")
            t = a.get_text(" ", strip=True)
            if u.startswith("http") and ".edu.cn" in urllib.parse.urlparse(u).netloc and ("招生" in t or "研究生" in t):
                return u, t
    except Exception:
        pass
    return None, None


def light_scan(base):
    """首页 + 最多 2 个列表页，单层"""
    docs = {}
    try:
        h = C.fetch(base)
        if not h:
            return docs
        ls = C.anchors(h, base)
    except Exception:
        return docs
    for t, u in ls:
        if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS):
            docs.setdefault(u, t[:120])
    lists = [u for t, u in ls if any(k in t for k in C.LIST_KEYS) and base.split("/")[2] in u][:2]
    for lu in lists:
        h2 = C.fetch(lu)
        if not h2:
            continue
        for t, u in C.anchors(h2, lu):
            if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS):
                docs.setdefault(u, t[:120])
    return docs


def work(row):
    name = row["name"]
    base, t = bing_site(name)
    if not base:
        return name, None, {}
    docs = light_scan(base)
    if len(docs) > 8:
        docs = dict(list(docs.items())[:8])
    return name, base, docs


def main():
    rows = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/all_schools.json", encoding="utf-8"))
    kn = known_names()
    others = [r for r in rows if norm(r["name"]) not in kn]
    print("普通院校:", len(others))
    res, sites = {}, {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for i, (name, base, docs) in enumerate(ex.map(work, others)):
            res[name] = [{"title": t, "url": u} for u, t in docs.items()]
            if base:
                sites[name] = base
            if i % 50 == 0:
                print(i, name, "site:", bool(base), "docs:", len(docs))
    json.dump(res, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(sites, open(r"D:/01-项目/rag-knowledge-qa/data/others_sites.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_dl = 0
    for name, docs in res.items():
        if docs:
            n_dl += C.download(name, docs)
    print("sites found:", len(sites), "| schools w/ docs:", sum(1 for v in res.values() if v), "| downloaded", n_dl)


if __name__ == "__main__":
    main()
