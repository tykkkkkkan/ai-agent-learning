"""重切之后给评测集重新钉 gold_chunk_id。

问题：清洗/切块规则一改，同一篇文档里的 chunk 编号会整体位移，评测集里记的 gold_chunk_id
（旧编号）就指到别的块上了 → 评测数字会莫名大跌（D 组 Recall@5 从 .970 掉到 .630 就是这么来的）。

做法：
  旧 chunk 的原文从 rag_chunks（v1 表）按 id 读回来（v1 没动过，还是旧切块）
  在新 data/chunks 同一篇文档里，找内容和它最像的那条（字符 4-gram 重合率），确认后替换编号。

用法：PYTHONPATH= backend/.venv/Scripts/python.exe backend/scripts/remap_gold.py [--apply]
"""
import argparse
import glob
import json
import os
import re
import sys

from pymilvus import MilvusClient

ROOT = r"D:/01-项目/rag-knowledge-qa"
TESTSETS = ["data/eval/testset_100.json", "data/eval/testset_small.json", "data/eval/testset_oral.json"]
CHUNKS = os.path.join(ROOT, "data/chunks")


def grams(s: str, n: int = 4) -> set:
    s = "".join(s.split())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))}


def jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def digit_sig(s: str) -> tuple:
    """表格行换了列名（列3 → 单科（满分＞100））文字不像，但数字序列还在。
    括号里的东西先去掉（「（满分=100）」里的 100 列名带来的，不是数据）。"""
    s = re.sub(r"（[^）]*）|\([^)]*\)|列\d+", "", s or "")
    return tuple(re.findall(r"\d+", s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    # 新 chunk 按文档归类
    by_doc: dict[str, list[tuple[str, str]]] = {}
    for p in glob.glob(os.path.join(CHUNKS, "*", "*.json")):
        for c in json.load(open(p, encoding="utf-8")):
            by_doc.setdefault(c["chunk_id"].split("_")[0], []).append((c["chunk_id"], c["content"]))

    client = MilvusClient(uri="http://localhost:19530")
    items, ids = {}, []
    for rel in TESTSETS:
        its = json.load(open(os.path.join(ROOT, rel), encoding="utf-8"))
        items[rel] = its
        ids += [it["gold_chunk_id"] for it in its if it.get("gold_chunk_id")]
    ids = sorted(set(ids))
    old = {}
    for i in range(0, len(ids), 100):
        part = ids[i:i + 100]
        res = client.query(collection_name="rag_chunks", filter=f'chunk_id in {json.dumps(part)}',
                           output_fields=["chunk_id", "content"], limit=200)
        for r in res:
            old[r["chunk_id"]] = r["content"]
    print("旧 gold 内容读回:", len(old), "/", len(ids))

    total = same = moved = missing = 0
    for rel, its in items.items():
        for it in its:
            gid = it.get("gold_chunk_id")
            if not gid:
                continue
            total += 1
            cands = by_doc.get(gid.split("_")[0], [])
            if any(cid == gid for cid, _ in cands):
                # 新切块里还有这个编号：再核对一下内容像不像
                cur = dict(cands)[gid]
                if jaccard(grams(old.get(gid, "")), grams(cur)) > 0.8:
                    same += 1
                    continue
            og = grams(old.get(gid, ""))
            best, score = None, 0.0
            for cid, content in cands:
                s = jaccard(og, grams(content))
                if s > score:
                    best, score = cid, s
            if score < 0.6:
                # 表格行：文字因列名改了不像，但数字序列一样 → 按数字序列找
                sig = digit_sig(old.get(gid, ""))
                if len(sig) >= 3:
                    hits = [cid for cid, content in cands if digit_sig(content) == sig]
                    if len(hits) == 1:
                        best, score = hits[0], 0.61
                    elif hits:
                        best = max(hits, key=lambda c: jaccard(og, grams(dict(cands)[c])))
                        score = 0.61
            thresh = 0.6 if score >= 0.6 else 0.3   # 文字块边界前后挪了几位：取同文档最像的那条，标记 approx
            if best and score >= thresh:
                it["gold_chunk_id_old"] = gid
                it["gold_chunk_id"] = best
                if score < 0.6:
                    it["gold_remap"] = "approx"
                moved += 1
            else:
                missing += 1
                print("  [没找到]", rel, it.get("id"), gid, "best", best, round(score, 2))
    print(f"共 {total} 条：编号没变 {same}，重钉 {moved}，找不到 {missing}")
    if args.apply:
        for rel, its in items.items():
            json.dump(its, open(os.path.join(ROOT, rel), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print("已写", rel)


if __name__ == "__main__":
    main()
