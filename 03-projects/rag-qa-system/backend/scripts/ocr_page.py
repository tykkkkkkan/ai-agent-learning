"""图片型文章页 OCR：把页面里的 <img> 下下来 → RapidOCR 出文字 → 写成一篇 HTML，走正常入库。

背景：河海、药大这类的复试分数线页面是图片（正文一张张图），解析器拿不到字。
用法：
  PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/ocr_page.py \
      --html "D:/01-项目/rag-knowledge-qa/data/raw/河海大学/xxx.html" \
      --url "https://gs.hhu.edu.cn/2025/0316/c17277a299599/page.htm" \
      --school 河海大学 --year 2025 --doc_type 分数线
"""
import argparse
import os
import re
import sys
import urllib.parse

import requests
from bs4 import BeautifulSoup
from rapidocr_onnxruntime import RapidOCR

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
RAW = r"D:/01-项目/rag-knowledge-qa/data/raw"
_ocr = None


def get_ocr():
    global _ocr
    if _ocr is None:
        _ocr = RapidOCR()
    return _ocr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--html", required=True)
    ap.add_argument("--url", default="")
    ap.add_argument("--school", required=True)
    ap.add_argument("--year", required=True)
    ap.add_argument("--doc_type", default="分数线")
    args = ap.parse_args()

    html = open(args.html, encoding="utf-8", errors="ignore").read()
    soup = BeautifulSoup(html, "lxml")
    base = args.url or ""
    srcs = []
    for img in soup.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if not src:
            continue
        u = urllib.parse.urljoin(base, src)
        if u not in srcs:
            srcs.append(u)
    print("图片数:", len(srcs), flush=True)

    ocr = get_ocr()
    texts = []
    for u in srcs:
        try:
            r = requests.get(u, timeout=30, headers=HDR)
            if len(r.content) < 8000:      # 小图标不要
                continue
            res, _ = ocr(r.content)
            if not res:
                continue
            lines = [t[1] for t in res]
            texts.append("\n".join(lines))
            print(f"  ok {len(r.content)}B → {len(lines)} 行", flush=True)
        except Exception as e:
            print("  ERR", u[:80], str(e)[:60])

    body = "\n\n".join(texts)
    if not body.strip():
        print("OCR 没出文字")
        return
    out_html = f"<html><head><meta charset='utf-8'></head><body><h1>{args.school}{args.year}年{args.doc_type}（OCR）</h1>" \
               f"<pre>{body}</pre></body></html>"
    fname = f"{args.year}_{args.doc_type}_{args.school}_OCR.html"
    path = os.path.join(RAW, args.school, fname)
    open(path, "w", encoding="utf-8").write(out_html)
    print("写出", path, len(body), "字")


if __name__ == "__main__":
    main()
