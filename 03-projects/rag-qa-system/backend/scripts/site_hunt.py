"""站点直采（不走搜索引擎）：给定学校招生网首页，两跳内把「分数线 / 专业目录」文章页找出来。

为什么需要它：360 搜一轮到后面就被限流（候选 0），搜索引擎靠不住；
招生网自己的栏目（硕士招生 / 通知公告）里直接挂着这些文章，顺着链接走更稳。

规则：
  A 跳：首页里含「硕士|招生|通知|公告|动态|简章|目录」的栏目链接（≤8 个）
  B 跳：栏目页里标题含「分数线|复试|基本要求|初试成绩|专业目录」的文章链接（≤40 个）
  C 跳：打开文章页 → 有正文（含总分/表格）就存 data/raw/<学校>/<年份>_<类型>_<学校>_<标题>.html
        requests 拿的是壳（JS 渲染）就 Playwright 渲染一次再判

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/site_hunt.py --school 浙江大学
      ... site_hunt.py --all   （脚本里 HUNT 表全部）
"""
import argparse
import json
import os
import re
import sys
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from coverage_fix import RAW, HDR, render, useful, official, san  # noqa: E402

LOG = r"D:/01-项目/rag-knowledge-qa/data/recrawl_log.json"
S = requests.Session()
S.headers.update(HDR)

# 缺分数线 / 缺年份的学校 → 招生网入口（来自 04-数据源清单.md）
HUNT = {
    "华东师范大学": "https://yjszs.ecnu.edu.cn/",
    "上海大学": "https://yjszs.shu.edu.cn/",
    "河海大学": "https://gs.hhu.edu.cn/17279/list.htm",
    "南京农业大学": "https://zsgz.njau.edu.cn/",
    "中国药科大学": "https://yjszs.cpu.edu.cn/",
    "南京师范大学": "https://yjszs.njnu.edu.cn/",
    "苏州大学": "https://yjs.suda.edu.cn/8386/list.htm",
    "浙江大学": "http://www.grs.zju.edu.cn/yjszs/",
    "上海财经大学": "https://yz.sufe.edu.cn/",
    "东南大学": "https://yzb.seu.edu.cn/",
    "南京航空航天大学": "https://graduate.nuaa.edu.cn/",
    "中国矿业大学": "https://yz.cumt.edu.cn/",
    "江南大学": "https://yz.jiangnan.edu.cn/",
}

COL_RE = re.compile(r"硕士|招生|通知|公告|动态|简章|目录|公示|复试")
ART_RE = re.compile(r"分数线|复试|基本要求|初试成绩|专业目录|复试线")
YEARS = ("2025", "2024")


def get(url: str, timeout=25):
    try:
        r = S.get(url, timeout=timeout)
        r.encoding = r.apparent_encoding or r.encoding
        return r.text or ""
    except Exception:
        return ""


def links(html: str, base: str):
    soup = BeautifulSoup(html or "", "lxml")
    out = []
    for a in soup.find_all("a", href=True):
        href = urllib.parse.urljoin(base, a["href"].strip())
        text = a.get_text(" ", strip=True)
        out.append((text, href))
    return out


def same_host(u: str, base: str) -> bool:
    hu = urllib.parse.urlparse(u).hostname or ""
    hb = urllib.parse.urlparse(base).hostname or ""
    hu2 = hu[4:] if hu.startswith("www.") else hu
    hb2 = hb[4:] if hb.startswith("www.") else hb
    return hu.endswith(hb) or hb.endswith(hu) or hu2 == hb2 or hu == hb


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--max_cols", type=int, default=8)
    ap.add_argument("--max_arts", type=int, default=40)
    args = ap.parse_args()
    names = list(HUNT) if args.all else [args.school]
    log = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else []

    for school in names:
        base = HUNT[school]
        d = os.path.join(RAW, school)
        os.makedirs(d, exist_ok=True)
        print(f"\n=== {school} {base}", flush=True)

        home = get(base)
        cols = []
        seen_c = set()
        for t, u in links(home, base):
            if same_host(u, base) and COL_RE.search(t) and u not in seen_c and not re.search(r"\.(pdf|xlsx?|docx?)$", u):
                seen_c.add(u)
                cols.append((t, u))
        def cscore(t):
            s = 0
            if "分数线" in t or "复试线" in t or "历年" in t: s += 5
            if "硕士" in t: s += 3
            if "招生" in t: s += 1
            if "博士" in t: s -= 5
            return s
        cols = [u for t, u in sorted(cols, key=lambda x: -cscore(x[0]))][:args.max_cols]
        print(f"  栏目 {len(cols)} 个: {cols[:4]}", flush=True)

        arts = {}
        for cu in cols:
            for t, u in links(get(cu), cu):
                if same_host(u, base) and ART_RE.search(t + " " + u) and u not in arts:
                    if re.search(r"博士", t):
                        continue
                    arts[u] = t[:100]
        print(f"  文章候选 {len(arts)}", flush=True)

        got = 0
        for u, t in list(arts.items())[:args.max_arts]:
            year = next((y for y in YEARS if y in t or y in u), "")
            if not year:
                continue
            dtype = "专业目录" if "目录" in t else "分数线"
            html = get(u)
            if not useful(html):
                html = render(u)
            if not useful(html):
                continue
            fname = f"{year}_{dtype}_{school}_{san(t)[:40]}.html"
            path = os.path.join(d, fname)
            open(path, "w", encoding="utf-8").write(html)
            log.append({"school": school, "year": year, "doc_type": dtype, "title": t, "url": u,
                        "file": fname, "status": "ok", "bytes": len(html), "kind": "site_hunt",
                        "ts": time.strftime("%m-%d %H:%M")})
            got += 1
            print(f"    ok {len(html)}B {fname[:70]}", flush=True)
            time.sleep(0.5)
        json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"  -> {school} 存了 {got} 篇", flush=True)


if __name__ == "__main__":
    main()
