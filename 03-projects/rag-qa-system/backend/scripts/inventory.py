"""数据覆盖盘点：936 所学校 × 年份 × 文档类型，看哪些格子空着。

输入：data/all_schools.json + data/collect_links*.json
输出：data/coverage.json
"""
import json
import re

YEARS = ("2024", "2025", "2026")
TYPES = {
    "分数线": ("分数线", "复试基本", "初试成绩基本要求", "成绩基本要求", "复试线"),
    "专业目录": ("专业目录", "招生目录", "招生专业"),
    "简章": ("简章", "章程"), "拟录取": ("拟录取", "录取名单"), "招生计划": ("招生计划", "招生人数"),
}

MANIFESTS = [
    r"D:/01-项目/rag-knowledge-qa/data/collect_links.json",
    r"D:/01-项目/rag-knowledge-qa/data/collect_links_211.json",
    r"D:/01-项目/rag-knowledge-qa/data/collect_links_others.json",
    r"D:/01-项目/rag-knowledge-qa/data/collect_links_others2.json",
]


def norm(n):
    return re.sub(r"[\s（）()]", "", n)


def main():
    schools = json.load(open(r"D:/01-项目/rag-knowledge-qa/data/all_schools.json", encoding="utf-8"))
    names = [s["name"] for s in schools]
    idx = {norm(n): n for n in names}

    cover = {n: {y: set() for y in YEARS} for n in names}
    for f in MANIFESTS:
        try:
            d = json.load(open(f, encoding="utf-8"))
        except Exception:
            continue
        for s, items in d.items():
            n = idx.get(norm(s))
            if not n:
                continue
            for it in items:
                t = it.get("title", "")
                y = next((yy for yy in YEARS if yy in t), None)
                if not y:
                    continue
                for ty, kws in TYPES.items():
                    if any(k in t for k in kws):
                        cover[n][y].add(ty)

    # 汇总
    print("=== 每个类型：有该年文档的学校数 ===")
    for y in YEARS:
        row = {ty: sum(1 for n in names if ty in cover[n][y]) for ty in TYPES}
        print(y, row)
    have25 = sum(1 for n in names if cover[n]["2025"])
    print("2025 至少有一类文档的学校:", have25, "/", len(names))

    out = {n: {y: sorted(cover[n][y]) for y in YEARS} for n in names}
    json.dump(out, open(r"D:/01-项目/rag-knowledge-qa/data/coverage.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # 缺口最大的：2025 一类都没有
    empty = [n for n in names if not cover[n]["2025"]]
    print("2025 完全没文档:", len(empty))
    print(empty[:60])


if __name__ == "__main__":
    main()
