"""扩充数据后的抽问：把新补的学校/年份逐个问一遍，看答不答得出、答的是什么。"""
import json
import sys

import requests

QS = [
    "上海交通大学 2025 年计算机专硕复试线是多少？",
    "上海交通大学 2024 年计算机专硕复试线是多少？",
    "华东师范大学 2024 年计算机专硕复试线是多少？",
    "南京大学 2024 年计算机专硕复试线是多少？",
    "复旦大学 2024 年计算机专硕复试线是多少？",
    "东南大学 2025 年计算机专硕复试线是多少？",
    "南京航空航天大学 2025 年计算机专硕复试线是多少？",
    "江南大学 2025 年计算机专硕复试线是多少？",
    "中国矿业大学 2024 年计算机专硕复试线是多少？",
    "中国矿业大学 2025 年计算机专硕复试线是多少？",
    "河海大学 2025 年计算机专硕复试线是多少？",
    "河海大学 2024 年计算机专硕复试线是多少？",
    "中国药科大学 2025 年复试线是多少？",
    "南京师范大学 2024 年计算机专硕复试线是多少？",
    "苏州大学 2025 年计算机技术专硕复试线是多少？",
    "上海大学 2025 年计算机专硕复试线是多少？",
    "同济大学 2025 年计算机专硕复试线是多少？",
    "浙江大学 2025 年计算机专硕复试线是多少？",
]


def main():
    ok = 0
    rows = []
    for q in QS:
        try:
            d = requests.post("http://127.0.0.1:8000/api/ask", json={"question": q}, timeout=180).json()
        except Exception as e:
            rows.append((q, "ERR", str(e)[:60], ""))

            continue
        found = d.get("found")
        ans = (d.get("answer") or "").replace("\n", " ")[:150]
        srcs = d.get("sources") or []
        tag = ""
        if srcs:
            s = srcs[0]
            tag = f"{s.get('school','')}/{s.get('year','')}/{str(s.get('doc_name',''))[:28]}"
        ok += bool(found)
        rows.append((q, found, ans, tag))
    for q, f, a, t in rows:
        print(f"[{'OK ' if f else 'NO '}] {q}\n      {a}\n      {t}")
    print(f"====== {ok}/{len(QS)} 有答案")


if __name__ == "__main__":
    main()
