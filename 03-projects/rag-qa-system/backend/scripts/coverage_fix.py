"""补覆盖 v2：30 所目标校定点抓 2024/2025 复试分数线 + 2025 专业目录。

上一版为什么不行：360 搜出的大多是转载站，官网页面很多是 JS 渲染（或者 SPA 路由不认直链），
requests 拿下来是壳。
这一版：
  1. 360 搜（site:edu.cn 优先 + 不带 site 各来一遍）→ 解 so.com 跳转 → 只留官方域
  2. 标题打分：带「复试基本分数线 / 复试分数线 / 分数线」优先，带「学院 / 系」的往后排
  3. requests 拿下来先看有没有正文（含 分数线/总分/表格）；没有就 Playwright + Edge 渲染一遍再判
  4. 页面里的 PDF/Excel 附件跟着下
  5. 文件名「年份_类型_学校_标题」+ 状态记 data/recrawl_log.json

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/coverage_fix.py [--school 上海交通大学]
"""
import argparse
import json
import os
import re
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
LOG = r"D:/01-项目/rag-knowledge-qa/data/recrawl_log.json"
HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
YEARS = ["2025", "2024"]

TARGETS = [
    "复旦大学", "上海交通大学", "同济大学", "华东师范大学", "华东理工大学", "东华大学",
    "上海外国语大学", "上海财经大学", "上海大学", "海军军医大学",
    "南京大学", "东南大学", "南京航空航天大学", "南京理工大学", "中国矿业大学", "河海大学",
    "江南大学", "南京农业大学", "中国药科大学", "南京师范大学", "苏州大学",
    "浙江大学", "清华大学", "北京大学", "中国人民大学", "中国科学技术大学",
    "武汉大学", "华中科技大学", "西安交通大学", "中山大学",
]

_S = requests.Session()
_S.headers.update(HDR)
_pw = None
_browser = None


def san(t: str) -> str:
    return re.sub(r'[\r\n\\/:*?"<>|]', "_", t or "")[:60]


def so_search(q, n=10):
    try:
        r = _S.get("https://www.so.com/s?q=" + urllib.parse.quote(q), timeout=20)
        soup = BeautifulSoup(r.text, "lxml")
        out = []
        for a in soup.select("h3 a"):
            u, t = a.get("href", ""), a.get_text(" ", strip=True)
            if u.startswith("http") and not any(x in t for x in ("视频", "图片", "文库")):
                out.append((t, u))
            if len(out) >= n:
                break
        return out
    except Exception:
        return []


def resolve(u: str, timeout=15) -> str:
    if "so.com/link" not in u:
        return u
    try:
        r = _S.get(u, timeout=timeout)
        m = re.search(r'window\.location\.replace\("([^"]+)"\)', r.text or "")
        if m:
            return m.group(1)
        m = re.search(r"URL='([^']+)'", r.text or "")
        return m.group(1) if m else r.url
    except Exception:
        return u


def official(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return host.endswith(".edu.cn") or host.endswith(".gov.cn") or "chsi.com.cn" in host


def title_score(t: str, school: str, year: str, kind: str) -> int:
    s = 0
    if "分数线" in t or "基本要求" in t or "复试线" in t:
        s += 3
    if year in t:
        s += 2
    if school in t or school.replace("大学", "") in t:
        s += 2
    if "学院" in t and "大学" not in t.split("学院")[0][-6:]:
        s -= 2      # 学院站点的院线，优先级低
    if "博士" in t:
        s -= 3
    if kind == "专业目录" and "专业目录" in t:
        s += 3
    return s


def render(url: str) -> str:
    """Playwright + 系统 Edge 渲染，返回 HTML 字符串（失败返回 ""）"""
    global _pw, _browser
    try:
        if _pw is None:
            from playwright.sync_api import sync_playwright
            _pw = sync_playwright().start()
            _browser = _pw.chromium.launch(channel="msedge", headless=True)
        pg = _browser.new_page()
        try:
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(4000)
            html = pg.content()
        finally:
            pg.close()
        return html
    except Exception:
        return ""


def useful(html: str) -> bool:
    """页面里到底有没有分数线正文：有表格 / 有总分 / 有一堆数字"""
    if not html:
        return False
    txt = BeautifulSoup(html, "lxml").get_text(" ")
    return ("总分" in txt) or (re.search(r"\d{3}", txt) is not None and "分数" in txt)


def attachments(page_url: str, html: str):
    soup = BeautifulSoup(html, "lxml")
    out, seen = [], set()
    for a in soup.find_all("a", href=True):
        href = urllib.parse.urljoin(page_url, a["href"])
        text = a.get_text(" ", strip=True)[:60]
        if re.search(r"\.(pdf|xlsx?|docx?)(\?|$)", href, re.I) and \
                re.search(r"分数线|复试|基本要求|目录|名单|成绩", text + href):
            if href not in seen:
                seen.add(href)
                out.append((text or "附件", href))
    return out


def save(path: str, content) -> int:
    if isinstance(content, str):
        content = content.encode("utf-8", "ignore")
    with open(path, "wb") as f:
        f.write(content)
    return len(content)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--school", default="")
    args = ap.parse_args()
    targets = [args.school] if args.school else TARGETS

    log = json.load(open(LOG, encoding="utf-8")) if os.path.exists(LOG) else []
    attempted = {(x["school"], x["year"], x["doc_type"], x.get("url")) for x in log if x.get("status") in ("ok",)}

    for school in targets:
        d = os.path.join(RAW, school)
        os.makedirs(d, exist_ok=True)
        for year in YEARS:
            for doc_type, kw in [("分数线", "硕士研究生复试基本分数线"), ("专业目录", "硕士研究生招生专业目录")]:
                if doc_type == "专业目录" and year == "2024":
                    continue
                qs = [f"site:edu.cn {school} {year} {kw}", f"{school} {year} 年{kw}", f"{school} {year} {kw}"]
                cands = {}
                for q in qs:
                    for t, u in so_search(q, 10):
                        fu = resolve(u)
                        if official(fu):
                            score = title_score(t, school, year, doc_type)
                            if fu not in cands or score > cands[fu][0]:
                                cands[fu] = (score, t)
                    if len([1 for v in cands.values() if v[0] >= 4]) >= 2:
                        break
                ranked = sorted(cands.items(), key=lambda kv: -kv[1][0])
                picked = [(u, t) for u, (s, t) in ranked[:2] if s >= 3]
                print(f"[{school}] {year} {doc_type}: 候选 {len(cands)} → 取 {len(picked)}", flush=True)
                for url, title in picked:
                    if (school, year, doc_type, url) in attempted:
                        continue
                    ext = ".pdf" if url.lower().split("?")[0].endswith(".pdf") else ".html"
                    fname = f"{year}_{kw}_{school}_{san(title)[:40]}{ext}"
                    path = os.path.join(d, fname)
                    rec = {"school": school, "year": year, "doc_type": doc_type, "title": title[:100],
                           "url": url, "file": fname, "status": "", "bytes": 0, "ts": time.strftime("%m-%d %H:%M")}
                    if ext == ".pdf":
                        try:
                            r = _S.get(url, timeout=40)
                            rec["bytes"] = save(path, r.content)
                            rec["status"] = "ok" if rec["bytes"] > 3000 else "small"
                        except Exception:
                            rec["status"] = "fetch_fail"
                    else:
                        try:
                            r = _S.get(url, timeout=30)
                            html = r.text
                        except Exception:
                            html = ""
                        if not useful(html):
                            html = render(url)      # 壳页面 → Edge 渲染
                        rec["bytes"] = save(path, html or "")
                        if useful(html):
                            rec["status"] = "ok"
                            for atitle, aurl in attachments(url, html)[:2]:
                                aext = ".pdf" if aurl.lower().split("?")[0].endswith(".pdf") else \
                                       (".xlsx" if aurl.lower().split("?")[0].endswith(("xlsx", "xls")) else ".html")
                                afname = f"{year}_{kw}_{school}_{san(atitle)[:40]}{aext}"
                                try:
                                    ar = _S.get(aurl, timeout=40)
                                    save(os.path.join(d, afname), ar.content)
                                    log.append({"school": school, "year": year, "doc_type": doc_type,
                                                "title": atitle[:100], "url": aurl, "file": afname,
                                                "status": "ok", "bytes": len(ar.content),
                                                "kind": "attachment", "ts": time.strftime("%m-%d %H:%M")})
                                    print(f"    附件 {len(ar.content)}B {afname[:70]}", flush=True)
                                except Exception:
                                    pass
                        else:
                            rec["status"] = "shell"
                    log.append(rec)
                    print(f"    [{rec['status']}] {rec['bytes']}B {fname[:70]}", flush=True)
                    time.sleep(0.8)
                json.dump(log, open(LOG, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n=== 汇总 ===")
    ok = [x for x in log if x.get("status") == "ok" and x.get("year") in YEARS and x.get("doc_type") == "分数线"]
    print("分数线 ok 学校数:", len({x["school"] for x in ok}), "/ 30")
    for s in targets:
        xs = [x for x in log if x["school"] == s and x.get("status") == "ok" and x.get("doc_type") == "分数线"]
        print(f"  {s}: {sorted({x['year'] for x in xs})}")


if __name__ == "__main__":
    main()
