"""用 Playwright（无头 chromium）重抓「空壳」页面。

只处理能在 collect_links*.json 里找到 URL 的空壳（title → 文件名 映射）。
覆盖 data/raw/<学校>/<文件>，并重新解析写 data/parsed。

跑法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/refetch_shell.py
"""
import asyncio
import glob
import json
import os
import re

from playwright.async_api import async_playwright

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
STATS = r"D:/01-项目/rag-knowledge-qa/data/parse_stats.json"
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


async def worker(sem, ctx, jobs, done):
    async with sem:
        for school, fname, url in jobs:
            page = await ctx.new_page()
            try:
                await page.goto(url, timeout=25000, wait_until="domcontentloaded")
                await page.wait_for_timeout(1500)
                html = await page.content()
                with open(os.path.join(RAW, school, fname), "w", encoding="utf-8") as fh:
                    fh.write(html)
                done[0] += 1
                print("OK", school, fname[:30], len(html))
            except Exception as e:
                print("ERR", school, fname[:30], str(e)[:80])
            finally:
                await page.close()


async def main():
    m = build_map()
    st = json.load(open(STATS, encoding="utf-8"))
    jobs = []
    for s, fn in st["empty_files"]:
        stem = fn.rsplit(".", 1)[0]
        url = m.get((s, stem))
        if url:
            jobs.append((s, fn, url))
    print("jobs", len(jobs))
    if not jobs:
        return
    done = [0]
    sem = asyncio.Semaphore(CONC)
    async with async_playwright() as p:
        browser = await p.chromium.launch(channel="msedge", headless=True)  # 用系统 Edge，不下载 chromium
        ctx = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124")
        await asyncio.gather(*[worker(sem, ctx, jobs[i::CONC], done) for i in range(CONC)])
        await browser.close()
    print("done", done[0], "/", len(jobs))


if __name__ == "__main__":
    asyncio.run(main())
