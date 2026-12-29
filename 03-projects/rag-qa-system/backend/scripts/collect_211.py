"""对 211（非 985）76 所学校跑同一套采集（复用 collect.py 的 scan/download）。

输出：data/collect_links_211.json，文件下载到 data/raw/<学校>/
"""
import json

import collect as C

C.OUT = r"D:/01-项目/rag-knowledge-qa/data/collect_links_211.json"

_d = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/211_domains.json", encoding="utf-8"))
C.SCHOOLS = {k: v.rstrip("/") for k, v in _d.items() if v}

if __name__ == "__main__":
    C.main()
