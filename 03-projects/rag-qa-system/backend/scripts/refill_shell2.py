"""第二轮补空壳：
1) 有 URL 的 132 个：Edge 渲染，等 networkidle + 3s
2) 没 URL 的 400 个（360 转载页）：重搜 360 拿链接，再用 Edge 渲染保存
"""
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


async def grab(ctx, url, path):
    page = await ctx.new_page()
    try:
        await page.goto(url, timeout=30000, wait_until="networkidle")
        await page.wait_for_timeout(3000)
        html = await page.content()
        with open(path, "w", encoding="utf-8") as f:
            f.write(html)
        return len(html)
    except Exception as e:
        return -1
    finally:
        await page.close()


async def main():
    m = build_map()
    st = json.load(open(STATS, encoding="utf-8"))
    emp = st["empty_files"]
    with_url, no_url = [], []
    for s, fn in emp:
        (with_url if (s, fn.rsplit(".", 1)[0]) in m else no_url).append((s, fn))
    print("有URL", len(with_url), "无URL", len(no_url))

    # 1) 有 URL 的：再渲染一次
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)
        ctx = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124")
        sem = asyncio.Semaphore(4)

        async def do_render(s, u, path):
            async with sem:
                n = await grab(ctx, u, path)
                print("R", "OK " if n > 0 else "ERR", s, os.path.basename(path)[:30], n)

        await asyncio.gather(*[do_render(s, m[(s, fn.rsplit('.', 1)[0])], os.path.join(RAW, s, fn))
                               for s, fn in with_url])

        # 2) 无 URL：按学校重搜 360
        byschool = collections.defaultdict(list)
        for s, fn in no_url:
            byschool[s].append(fn)
        todo = []
        for s in byschool:
            seen = set()
            for q in QS:
                for t, u in so_search(q.format(s=s)):
                    if u in seen:
                        continue
                    seen.add(u)
                    todo.append((s, t, u))
        print("360 重搜到链接", len(todo))

        async def do_new(s, t, u):
            async with sem:
                name = san(t)[:60] + ".html"
                path = os.path.join(RAW, s, name)
                n = await grab(ctx, u, path)
                print("N", "OK " if n > 0 else "ERR", s, name[:30], n)

        await asyncio.gather(*[do_new(s, t, u) for s, t, u in todo])
        await browser.close()


if __name__ == "__main__":
    asyncio.run(main())
