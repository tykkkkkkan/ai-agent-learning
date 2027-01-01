"""按栏目列表爬文章：复试办法 / 拟录取名单 / 分数线细则这类「一篇文章一个名单」的页面。

用法：
  python crawl_articles.py --school 复旦大学 \
      --col https://gsao.fudan.edu.cn/nlqksmd_15906/list.htm --name 拟录取名单 \
      --kw "复试|拟录取|名单" --pages 6 --since 2023
列表分页：list.htm → list2.htm → list3.htm（万校（wisedu）建站通用）。
"""
import argparse
import html
import re
import time

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
OUT = r"D:/01-项目/rag-knowledge-qa/data/raw/{school}/{year}_{name}_{school}_{title}.html"


def page_url(col: str, i: int) -> str:
    if i == 1:
        return col
    return re.sub(r"list\.htm$", f"list{i}.htm", col)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", required=True)
    ap.add_argument("--col", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--kw", default=r"复试|拟录取|录取名单")
    ap.add_argument("--pages", type=int, default=4)
    ap.add_argument("--since", type=int, default=2023)
    args = ap.parse_args()

    s = requests.Session()
    s.headers.update(HDR)
    seen, items = set(), []
    for i in range(1, args.pages + 1):
        u = page_url(args.col, i)
        try:
            r = s.get(u, timeout=30)
            r.encoding = r.apparent_encoding or r.encoding
        except Exception as e:
            print("list ERR", u, str(e)[:50]); break
        if r.status_code != 200:
            break
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.find_all("a", href=True):
            t = a.get_text(" ", strip=True)
            if not t or not re.search(args.kw, t):
                continue
            m = re.search(r"(20\d{2})", t)
            if m and int(m.group(1)) < args.since:
                continue
            href = requests.compat.urljoin(u, a["href"])
            if href in seen or not href.startswith("http"):
                continue
            seen.add(href)
            items.append((t, href))
        time.sleep(0.3)
    print(args.name, "命中", len(items), "篇", flush=True)

    n = 0
    for title, href in items:
        try:
            r = s.get(href, timeout=30)
            r.encoding = r.apparent_encoding or r.encoding
        except Exception:
            continue
        m = re.search(r"(20\d{2})", title)
        year = m.group(1) if m else ""
        safe = re.sub(r"[^\w\u4e00-\u9fff]+", "", title)[:26]
        path = rf"D:/01-项目/rag-knowledge-qa/data/raw/{args.school}/{year or '0000'}_{args.name}_{args.school}_{safe}.html"
        open(path, "w", encoding="utf-8").write(r.text)
        n += 1
        time.sleep(0.15)
    print("存了", n, "篇", flush=True)


if __name__ == "__main__":
    main()
