"""采集：985 / 211 / 普通院校 三档统一入口。

用法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/collect.py --scope 985
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/collect.py --scope 211
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/collect.py --scope other

985 / 211：首页 → 列表页（最多 6 个）→「下一页」翻 3 层 → 收 2024–2026 文档 → 下载
普通院校：Bing「XX 研究生招生网」找官网 → 首页 + 2 个列表页（每校最多 8 份）

结果：data/raw/<学校>/，链接清单 data/collect_links_<scope>.json
"""
import argparse
import json
import os
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
YEARS = ("2024", "2025", "2026")
DOC_KEYS = ("分数线", "复试", "专业目录", "招生简章", "简章", "拟录取", "招生计划", "招生章程", "录取名单")
LIST_KEYS = ("硕士招生", "硕士研究生", "招生信息", "通知公告", "招生动态", "简章目录", "招生简章", "招生目录")
RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
DATA = r"D:/01-项目/rag-knowledge-qa/data"

SCHOOLS_985 = {
    "北京大学": "https://admission.pku.edu.cn", "清华大学": "https://yz.tsinghua.edu.cn",
    "中国人民大学": "https://pgs.ruc.edu.cn", "北京航空航天大学": "https://yzb.buaa.edu.cn",
    "北京理工大学": "https://yz.bit.edu.cn", "中国农业大学": "https://yz.cau.edu.cn",
    "北京师范大学": "https://yz.bnu.edu.cn", "中央民族大学": "https://yjszs.muc.edu.cn",
    "南开大学": "https://yzb.nankai.edu.cn", "天津大学": "https://yzb.tju.edu.cn",
    "重庆大学": "https://yz.cqu.edu.cn", "大连理工大学": "https://gs.dlut.edu.cn",
    "东北大学": "https://yz.neu.edu.cn", "吉林大学": "https://yzb.jlu.edu.cn",
    "哈尔滨工业大学": "https://yzb.hit.edu.cn", "复旦大学": "https://gsao.fudan.edu.cn",
    "同济大学": "https://yz.tongji.edu.cn", "上海交通大学": "https://yzb.sjtu.edu.cn",
    "华东师范大学": "https://yjszs.ecnu.edu.cn", "南京大学": "https://grawww.nju.edu.cn",
    "东南大学": "https://yzb.seu.edu.cn", "浙江大学": "https://www.grs.zju.edu.cn/yjszs",
    "中国科学技术大学": "https://yz.ustc.edu.cn", "厦门大学": "https://gs.xmu.edu.cn",
    "山东大学": "https://yz.sdu.edu.cn", "中国海洋大学": "https://yz.ouc.edu.cn",
    "武汉大学": "https://yz.whu.edu.cn", "华中科技大学": "https://gszs.hust.edu.cn",
    "中南大学": "https://gra.csu.edu.cn", "湖南大学": "https://gra.hnu.edu.cn",
    "国防科技大学": "https://yjszs.nudt.edu.cn", "中山大学": "https://graduate.sysu.edu.cn",
    "华南理工大学": "https://yz.scut.edu.cn", "四川大学": "https://yz.scu.edu.cn",
    "电子科技大学": "https://yz.uestc.edu.cn", "西安交通大学": "https://yz.xjtu.edu.cn",
    "西北工业大学": "https://yzb.nwpu.edu.cn", "西北农林科技大学": "https://yz.nwafu.edu.cn",
    "兰州大学": "https://yz.lzu.edu.cn",
}


def load_211() -> dict:
    d = json.load(open(os.path.join(DATA, "211_domains.json"), encoding="utf-8"))
    return {k: v.rstrip("/") for k, v in d.items() if v}


def fetch(url, timeout=15):
    for u in (url, url.replace("https://", "http://") if url.startswith("https://") else None):
        if not u:
            continue
        try:
            r = requests.get(u, timeout=timeout, headers=HDR)
            r.encoding = r.apparent_encoding or "utf-8"
            return r.text
        except Exception:
            continue
    return None


def anchors(html, base):
    soup = BeautifulSoup(html, "lxml")
    return [(a.get_text(" ", strip=True), urllib.parse.urljoin(base, a["href"]))
            for a in soup.find_all("a", href=True) if a.get_text(" ", strip=True)]


def _is_next(text):
    return any(k in text for k in ("下一页", "下页", "Next", "next"))


def scan_school(base):
    """985/211 用：首页 → 列表页 → 翻页。返回 {url: title}"""
    home = fetch(base)
    if not home:
        return {}, "首页挂了"
    links = anchors(home, base)
    docs = {u: t[:120] for t, u in links if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS)}
    lists, seen = [], set()
    for t, u in links:
        if any(k in t for k in LIST_KEYS) and base.split("/")[2] in u and u not in seen:
            seen.add(u)
            lists.append(u)

    pages = 0
    for lu in lists[:6]:
        cur = lu
        for _ in range(3):
            html = fetch(cur)
            pages += 1
            if not html:
                break
            pl = anchors(html, cur)
            for t, u in pl:
                if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS):
                    docs.setdefault(u, t[:120])
            nxt = next((u for t, u in pl if _is_next(t) and ("page" in u.lower() or "list" in u.lower())), None)
            if not nxt or nxt in seen:
                break
            seen.add(nxt)
            cur = nxt
    return docs, f"列表页 {pages} 命中 {len(docs)}"


def download(school, links):
    """links: [{title, url}] → data/raw/<school>/"""
    d = os.path.join(RAW, school)
    os.makedirs(d, exist_ok=True)
    n = 0
    for it in links:
        url = it["url"]
        ext = ".pdf" if url.lower().split("?")[0].endswith(".pdf") else ".html"
        fname = re.sub(r'[\r\n\\/:*?"<>|]', "_", it["title"])[:60] + ext
        p = os.path.join(d, fname)
        if os.path.exists(p):
            n += 1
            continue
        try:
            r = requests.get(url, timeout=25, headers=HDR)
            r.raise_for_status()
            with open(p, "wb") as f:
                f.write(r.content)
            n += 1
        except Exception:
            pass
    return n


# ---------- 普通院校：Bing 找官网 + 轻量扫 ----------

def bing_site(name):
    q = f"{name} 研究生招生网"
    try:
        r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
        soup = BeautifulSoup(r.text, "lxml")
        for a in soup.select("h2 a"):
            u, t = a.get("href", ""), a.get_text(" ", strip=True)
            if u.startswith("http") and ".edu.cn" in urllib.parse.urlparse(u).netloc and ("招生" in t or "研究生" in t):
                return u
    except Exception:
        pass
    return None


def light_scan(base):
    """普通院校用：首页 + 最多 2 个列表页，单层"""
    docs = {}
    h = fetch(base)
    if not h:
        return docs
    ls = anchors(h, base)
    for t, u in ls:
        if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS):
            docs.setdefault(u, t[:120])
    for lu in [u for t, u in ls if any(k in t for k in LIST_KEYS) and base.split("/")[2] in u][:2]:
        h2 = fetch(lu)
        if h2:
            for t, u in anchors(h2, lu):
                if any(y in t for y in YEARS) and any(k in t for k in DOC_KEYS):
                    docs.setdefault(u, t[:120])
    return dict(list(docs.items())[:8])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scope", choices=["985", "211", "other"], required=True)
    args = ap.parse_args()

    if args.scope in ("985", "211"):
        schools = SCHOOLS_985 if args.scope == "985" else load_211()
        out = {}
        for name, base in schools.items():
            try:
                docs, info = scan_school(base)
                out[name] = [{"title": t, "url": u} for u, t in docs.items()]
                print(f"{name}\t{info}\t下载 {download(name, out[name])}")
            except Exception as e:
                print(f"{name}\tERR {type(e).__name__} {str(e)[:50]}")
        json.dump(out, open(os.path.join(DATA, f"collect_links_{args.scope}.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    else:
        rows = json.load(open(os.path.join(DATA, "all_schools.json"), encoding="utf-8"))
        known = set(SCHOOLS_985) | set(load_211())
        sites_path = os.path.join(DATA, "others_sites.json")
        sites = json.load(open(sites_path, encoding="utf-8")) if os.path.exists(sites_path) else {}
        out = {}
        for r in rows:
            name = r["name"]
            if name in known:
                continue
            base = sites.get(name) or bing_site(name)
            if not base:
                continue
            sites[name] = base
            docs = light_scan(base)
            out[name] = [{"title": t, "url": u} for u, t in docs.items()]
            if docs:
                print(f"{name}\t{len(docs)}\t下载 {download(name, out[name])}")
        json.dump(sites, open(sites_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        json.dump(out, open(os.path.join(DATA, "collect_links_other.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("普通院校工具有文档:", sum(1 for v in out.values() if v))


if __name__ == "__main__":
    main()
