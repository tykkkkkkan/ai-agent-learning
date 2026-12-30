"""空壳页面重抓：Playwright + 系统 Edge（channel="msedge"，不下载 chromium）。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/refetch.py
    ... refetch.py --phase url      # 只重抓有 URL 的
    ... refetch.py --phase search   # 只重搜没 URL 的（360）

读 data/parse_stats.json 里的 empty_files，覆盖 data/raw/<学校>/<文件>，之后重跑 parse.py。
"""
import argparse
import asyncio
import collections
import glob
import json
import os
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
STATS = r"D:/01-项目/rag-knowledge-qa/data/parse_stats.json"
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
QS = ["{s} 2025 硕士研究生复试分数线", "{s} 2025 硕士研究生拟录取名单"]
CONC = 4


def san(t: str) -> str:
    return re.sub(r'[\r\n\\/:*?"<>|]', "_", t)[:60]


def build_map():
    m = {}
    for f in glob.glob(r"D:/01-项目/rag-knowledge-qa/data/collect_links*.json"):
        d = json.load(open(f, encoding="utf-8"))
        for s, items in d.items():
            for it in items:
                m[(s, san(it["title"]))] = it["url"]
    return m


def so_search(q):
    try:
        r = requests.get("https://www.so.com/s?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
        soup = BeautifulSoup(r.text, "lxml")
        out = []
        for a in soup.select("h3 a"):
            u, t = a.get("href", ""), a.get_text(" ", strip=True)
            if u.startswith("http") and not any(x in u for x in ("wenku.so.com", "image.so.com", "ai.so.com", "tv.so.com")):
                out.append((t, u))
        return out[:3]
    except Exception:
        return []


async def grab(ctx, url, path):
    page = await ctx.new_page()
    try:
        await page.goto(url, timeout=30000, wait_until="networkidle")
        await page.wait_for_timeout(2500)
        html = await page.content()
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        return len(html)
    except Exception:
        return -1
    finally:
        await page.close()


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", choices=["url", "search", "all"], default="all")
    args = ap.parse_args()

    m = build_map()
    st = json.load(open(STATS, encoding="utf-8"))
    emp = st["empty_files"]
    with_url = [(s, fn) for s, fn in emp if (s, fn.rsplit(".", 1)[0]) in m]
    no_url = [(s, fn) for s, fn in emp if (s, fn.rsplit(".", 1)[0]) not in m]
    print("有URL", len(with_url), "无URL", len(no_url))

    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        ctx = await browser.new_context(user_agent=HDR["User-Agent"])
        sem = asyncio.Semaphore(CONC)

        if args.phase in ("url", "all"):
            async def do(s, fn):
                async with sem:
                    n = await grab(ctx, m[(s, fn.rsplit(".", 1)[0])], os.path.join(RAW, s, fn))
                    print("R", "OK" if n > 0 else "ERR", s, fn[:30], n)

            await asyncio.gather(*[do(s, fn) for s, fn in with_url])

        if args.phase in ("search", "all"):
            byschool = collections.defaultdict(list)
            for s, fn in no_url:
                byschool[s].append(fn)
            todo = []
            for s in byschool:
                seen = set()
                for q in QS:
                    for t, u in so_search(q.format(s=s)):
                        if u not in seen:
                            seen.add(u)
                            todo.append((s, t, u))
            print("360 重搜到链接", len(todo))

            async def do_new(s, t, u):
                async with sem:
                    path = os.path.join(RAW, s, san(t)[:60] + ".html")
                    n = await grab(ctx, u, path)
                    print("N", "OK" if n > 0 else "ERR", s, os.path.basename(path)[:30], n)

            await asyncio.gather(*[do_new(s, t, u) for s, t, u in todo])

        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
