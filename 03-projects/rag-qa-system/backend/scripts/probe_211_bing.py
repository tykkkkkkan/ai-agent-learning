"""211 里探测失败的那些 —— 用 Bing 搜「XX 研究生招生网」，自动挑官方域名。

输入：data/211_domains.json（probe_211.py 的输出，失败的值为 null）
输出：更新同一文件，把搜到的 URL 填进去
"""
import json
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
PATH = r"D:/01-项目/rag-knowledge-qa/data/211_domains.json"


def bing(q):
    r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
    soup = BeautifulSoup(r.text, "lxml")
    out = []
    for a in soup.select("h2 a"):
        out.append((a.get_text(strip=True), a.get("href", "")))
    return out


def pick(school, cand):
    """挑 edu.cn 官方站点：优先标题带招生/研究生、域名含 yz/yjs/zs 的"""
    best = None
    for t, u in cand:
        if not u.startswith("http") or ".edu.cn" not in u:
            continue
        host = urllib.parse.urlparse(u).netloc
        score = 0
        if "招生" in t:
            score += 2
        if "研究生" in t:
            score += 1
        if re.search(r"(^|\.)(yz|yzb|yjs|yjsy|zsb|yjszs|gra|grs|gs)\.", host):
            score += 2
        if score > 0 and (best is None or score > best[0]):
            best = (score, u, t)
    return best


def main():
    d = json.load(open(PATH, encoding="utf-8"))
    fixed = 0
    for school, url in list(d.items()):
        if url:
            continue
        try:
            cand = bing(f"{school} 研究生招生网")
            b = pick(school, cand)
            if b:
                d[school] = b[1]
                fixed += 1
                print("OK  ", school, b[1], "|", b[2][:40])
            else:
                print("FAIL", school)
        except Exception as e:
            print("ERR ", school, str(e)[:50])
    json.dump(d, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("fixed", fixed, "| total", sum(1 for v in d.values() if v), "/", len(d))


if __name__ == "__main__":
    main()
