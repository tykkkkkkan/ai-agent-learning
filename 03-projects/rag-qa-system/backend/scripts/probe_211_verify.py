"""校验 211 招生网域名：host 必须属于该校主域名；不对的用 Bing site: 重搜。"""
import json
import re
import urllib.parse

import requests
from bs4 import BeautifulSoup

HDR = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124"}
PATH = r"D:/01-项目/rag-knowledge-qa/data/211_domains.json"

DOMAINS = {
    "北京交通大学": "bjtu.edu.cn", "北京工业大学": "bjut.edu.cn", "北京科技大学": "ustb.edu.cn",
    "北京化工大学": "buct.edu.cn", "北京邮电大学": "bupt.edu.cn", "北京林业大学": "bjfu.edu.cn",
    "北京中医药大学": "bucm.edu.cn", "北京外国语大学": "bfsu.edu.cn", "中国传媒大学": "cuc.edu.cn",
    "中央财经大学": "cufe.edu.cn", "对外经济贸易大学": "uibe.edu.cn", "北京体育大学": "bsu.edu.cn",
    "中央音乐学院": "ccmusic.edu.cn", "中国政法大学": "cupl.edu.cn", "华北电力大学": "ncepu.edu.cn",
    "天津医科大学": "tmu.edu.cn", "河北工业大学": "hebut.edu.cn", "太原理工大学": "tyut.edu.cn",
    "内蒙古大学": "imu.edu.cn", "辽宁大学": "lnu.edu.cn", "大连海事大学": "dlmu.edu.cn",
    "延边大学": "ybu.edu.cn", "东北师范大学": "nenu.edu.cn", "哈尔滨工程大学": "hrbeu.edu.cn",
    "东北农业大学": "neau.edu.cn", "东北林业大学": "nefu.edu.cn", "华东理工大学": "ecust.edu.cn",
    "东华大学": "dhu.edu.cn", "上海外国语大学": "shisu.edu.cn", "上海财经大学": "sufe.edu.cn",
    "上海大学": "shu.edu.cn", "海军军医大学": "smmu.edu.cn", "苏州大学": "suda.edu.cn",
    "南京航空航天大学": "nuaa.edu.cn", "南京理工大学": "njust.edu.cn", "中国矿业大学": "cumt.edu.cn",
    "河海大学": "hhu.edu.cn", "江南大学": "jiangnan.edu.cn", "南京农业大学": "njau.edu.cn",
    "中国药科大学": "cpu.edu.cn", "南京师范大学": "njnu.edu.cn", "安徽大学": "ahu.edu.cn",
    "合肥工业大学": "hfut.edu.cn", "福州大学": "fzu.edu.cn", "南昌大学": "ncu.edu.cn",
    "中国石油大学(华东)": "upc.edu.cn", "中国石油大学(北京)": "cup.edu.cn",
    "郑州大学": "zzu.edu.cn", "中国地质大学(武汉)": "cug.edu.cn",
    "中国地质大学(北京)": "cugb.edu.cn", "中国矿业大学(北京)": "cumtb.edu.cn",
    "武汉理工大学": "whut.edu.cn", "华中农业大学": "hzau.edu.cn", "华中师范大学": "ccnu.edu.cn",
    "中南财经政法大学": "zuel.edu.cn", "湖南师范大学": "hunnu.edu.cn", "暨南大学": "jnu.edu.cn",
    "华南师范大学": "scnu.edu.cn", "广西大学": "gxu.edu.cn", "海南大学": "hainu.edu.cn",
    "西南交通大学": "swjtu.edu.cn", "四川农业大学": "sicau.edu.cn", "西南财经大学": "swufe.edu.cn",
    "西南大学": "swu.edu.cn", "贵州大学": "gzu.edu.cn", "云南大学": "ynu.edu.cn",
    "西藏大学": "utibet.edu.cn", "西北大学": "nwu.edu.cn", "西安电子科技大学": "xidian.edu.cn",
    "长安大学": "chd.edu.cn", "陕西师范大学": "snnu.edu.cn", "空军军医大学": "fmmu.edu.cn",
    "青海大学": "qhu.edu.cn", "宁夏大学": "nxu.edu.cn", "新疆大学": "xju.edu.cn",
    "石河子大学": "shzu.edu.cn",
}


def on_domain(url, domain):
    host = urllib.parse.urlparse(url).netloc
    return host == domain or host.endswith("." + domain)


def bing(q):
    r = requests.get("https://cn.bing.com/search?q=" + urllib.parse.quote(q), timeout=20, headers=HDR)
    soup = BeautifulSoup(r.text, "lxml")
    return [(a.get_text(" ", strip=True), a.get("href", "")) for a in soup.select("h2 a")]


def main():
    d = json.load(open(PATH, encoding="utf-8"))
    bad = []
    for s, u in d.items():
        if u and not on_domain(u, DOMAINS[s]):
            bad.append(s)
    print("不合校域名的:", len(bad), bad)

    for s in bad:
        d[s] = None                      # 清掉错配的
    for s, u in list(d.items()):
        if u:
            continue
        dom = DOMAINS[s]
        try:
            cand = bing(f"site:{dom} 研究生招生") + bing(f"site:{dom} 硕士招生 招生网")
            hit = next((x for x in cand if on_domain(x[1], dom)), None)
            if hit:
                d[s] = hit[1]
                print("OK  ", s, hit[1], "|", hit[0][:40])
            else:
                print("FAIL", s)
        except Exception as e:
            print("ERR ", s, str(e)[:50])
    json.dump(d, open(PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("valid", sum(1 for s, u in d.items() if u and on_domain(u, DOMAINS[s])), "/", len(d))


if __name__ == "__main__":
    main()
