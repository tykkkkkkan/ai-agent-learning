"""39 所 985 研究生招生网 —— 全量文档采集（多列表页 + 翻页 + 三年）。

流程：首页 → 找列表页（硕士招生/通知/简章目录…）→ 每个列表页翻 2 页
     → 收所有标题带 2024/2025/2026 的文档链接 → 下载到 data/raw/<学校>/

输出：
    data/collect_links.json   {学校: [{title,url}, ...]}
    data/raw/<学校>/*.pdf|html

跑法（项目根目录）：
    PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/collect.py
"""
import json
import os
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
YEARS = ("2024", "2025", "2026")
DOC_KEYS = ("分数线", "复试", "专业目录", "招生简章", "简章", "拟录取", "招生计划", "招生章程", "录取名单")
LIST_KEYS = ("硕士招生", "硕士研究生", "招生信息", "通知公告", "招生动态", "简章目录", "招生简章", "招生目录")

SCHOOLS = {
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

RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
OUT = r"D:/01-项目/rag-knowledge-qa/data/collect_links.json"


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
    out = []
    for a in soup.find_all("a", href=True):
        t = a.get_text(" ", strip=True)
        href = urllib.parse.urljoin(base, a["href"])
        if t:
            out.append((t, href))
    return out


def is_next(text):
    return any(k in text for k in ("下一页", "下页", "Next", "next", ">"))


def scan_school(name):
    base = SCHOOLS[name]
    home = fetch(base)
    if not home:
        return [], "首页挂了"
    links = anchors(home, base)
    docs = {}

    def ok_year(t):
        return any(y in t for y in YEARS)

    for t, u in links:
        if ok_year(t) and any(k in t for k in DOC_KEYS):
            docs.setdefault(u, t[:120])

    lists = []
    seen = set()
    for t, u in links:
        if any(k in t for k in LIST_KEYS) and base.split("/")[2] in u and u not in seen:
            seen.add(u)
            lists.append(u)

    pages = 0
    for lu in lists[:6]:
        cur = lu
        for _ in range(3):          # 列表页最多翻 2 层
            html = fetch(cur)
            pages += 1
            if not html:
                break
            page_links = anchors(html, cur)
            for t, u in page_links:
                if ok_year(t) and any(k in t for k in DOC_KEYS):
                    docs.setdefault(u, t[:120])
            nxt = next((u for t, u in page_links if is_next(t) and ("page" in u.lower() or "list" in u.lower())), None)
            if not nxt or nxt in seen:
                break
            seen.add(nxt)
            cur = nxt

    return [{"title": t, "url": u} for u, t in docs.items()], f"列表页 {pages} 命中 {len(docs)}"


def download(name, links):
    d = os.path.join(RAW, name)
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


def main():
    res = {}
    for name in SCHOOLS:
        try:
            docs, info = scan_school(name)
            res[name] = docs
            n = download(name, docs)
            print(f"{name}\t{info}\t下载 {n}")
        except Exception as e:
            res[name] = []
            print(f"{name}\tERR {type(e).__name__} {str(e)[:50]}")
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("total links:", sum(len(v) for v in res.values()))


if __name__ == "__main__":
    main()
