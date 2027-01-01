"""查「挂错学校」的文件：文件名/标题里写着别的学校名，却存到了这所学校目录下。

来源：搜索引擎给的结果标题可能张冠李戴（「上海海洋大学 2024 复试分数线」被搜成「上海外国语大学」），
抓下来后如果不管，检索会答成别的学校的数据 —— 必须清掉。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/audit_mismatch.py [--delete]
"""
import argparse
import hashlib
import json
import os
import re
import sys

from pymilvus import MilvusClient

ROOT = r"D:/01-项目/rag-knowledge-qa/data"
RAW, PARSED, CLEANED, CHUNKS = (os.path.join(ROOT, x) for x in ("raw", "parsed", "cleaned", "chunks"))
SCHOOLS_JSON = os.path.join(ROOT, "all_schools.json")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--delete", action="store_true")
    args = ap.parse_args()

    names = {s["name"] for s in json.load(open(SCHOOLS_JSON, encoding="utf-8"))}
    long_names = sorted([n for n in names if len(n) >= 4], key=len, reverse=True)

    bad = []
    for school in os.listdir(RAW):
        sp = os.path.join(RAW, school)
        if not os.path.isdir(sp):
            continue
        for fn in os.listdir(sp):
            key = fn[:-5] if fn.endswith(".json") else fn
            flat = re.sub(r"\s+", "", key)
            if school in flat or school.replace("大学", "") in flat:
                continue
            hits = [n for n in long_names if n in flat and n != school and n not in school and school not in n]
            if hits:
                bad.append((school, fn, hits[:2]))

    print(f"疑似挂错学校 {len(bad)} 个：")
    for school, fn, hits in bad:
        print(f"  [{school}] {fn[:70]}  ← 文件里是 {hits}")

    if not args.delete or not bad:
        return
    client = MilvusClient(uri="http://localhost:19530")
    for school, fn, _ in bad:
        key = fn + ".json"
        did = hashlib.md5(f"{school}/{key}".encode("utf-8")).hexdigest()[:10]
        client.delete(collection_name="rag_chunks_v2", filter=f'doc_id == "{did}"')
        for d in (RAW, PARSED, CLEANED, CHUNKS):
            p = os.path.join(d, school, fn if d == RAW else key)
            if os.path.exists(p):
                os.remove(p)
    client.flush("rag_chunks_v2")
    print("已删除", len(bad), "份（raw/parsed/cleaned/chunks + Milvus）")


if __name__ == "__main__":
    main()
