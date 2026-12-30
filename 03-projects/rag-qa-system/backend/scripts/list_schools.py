"""研招网院校库 -> 全国硕士招生单位名单（学校名 + schId + 省）。

入口：https://yz.chsi.com.cn/sch/search.do?ssdm=<省代码>&start=<20的倍数>
输出：data/all_schools.json  [{name, schId, province}]
"""
import json
import re
import time

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
PROV = {
    "11": "北京", "12": "天津", "13": "河北", "14": "山西", "15": "内蒙古",
    "21": "辽宁", "22": "吉林", "23": "黑龙江", "31": "上海", "32": "江苏",
    "33": "浙江", "34": "安徽", "35": "福建", "36": "江西", "37": "山东",
    "41": "河南", "42": "湖北", "43": "湖南", "44": "广东", "45": "广西",
    "46": "海南", "50": "重庆", "51": "四川", "52": "贵州", "53": "云南",
    "54": "西藏", "61": "陕西", "62": "甘肃", "63": "青海", "64": "宁夏", "65": "新疆",
}
OUT = r"D:/01-项目/rag-knowledge-qa/data/all_schools.json"


def main():
    all_rows = {}
    s = requests.Session()
    s.headers.update(HDR)
    for code, pname in PROV.items():
        start = 0
        got = 0
        while start <= 600:
            try:
                r = s.get(f"https://yz.chsi.com.cn/sch/search.do?ssdm={code}&start={start}", timeout=20)
            except Exception:
                break
            soup = BeautifulSoup(r.text, "lxml")
            links = soup.select("a[href*='schoolInfo--schId-']")
            if not links:
                break
            for a in links:
                m = re.search(r"schId-(\d+)", a["href"])
                name = a.get_text(" ", strip=True)
                if m and name:
                    all_rows.setdefault(m.group(1), {"name": name, "schId": m.group(1), "province": pname})
            got += len(links)
            if len(links) < 20:
                break
            start += 20
            time.sleep(0.3)
        print(pname, got)
    rows = list(all_rows.values())
    json.dump(rows, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", len(rows))


if __name__ == "__main__":
    main()
