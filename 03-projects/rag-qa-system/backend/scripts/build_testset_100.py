"""拼 100 题测试集 → data/eval/testset_100.json

组成：
  - 30 题 testset_small.json（复旦结构化 20 + 其他校人工 10）
  - 40 题 llm_generated.json（DeepSeek 出题，人工剔除废题后）
  - 30 题 llm_generated2.json（同上）
ID：LLM 题统一改 Y01..Y70
"""
import json

ROOT = r"D:/01-项目/rag-knowledge-qa/data/eval/"

# 人工过了一遍，剔除的废题（浏览器/附件/栏目/「这个通知」之类）
DROP1 = {"T07", "T08", "T09", "T11", "T17", "T22", "T23", "T24", "T25", "T35",
         "T37", "T38", "T42", "T44", "T45", "T46", "T47", "T51", "T53"}
DROP2 = {"T05", "T06", "T07", "T08", "T12", "T22", "T26", "T28", "T29", "T39",
         "T40", "T45"}


def load(name):
    return json.load(open(ROOT + name, encoding="utf-8"))


def main():
    base = load("testset_small.json")
    a = [x for x in load("llm_generated.json") if x["id"] not in DROP1]
    b = [x for x in load("llm_generated2.json") if x["id"] not in DROP2][:30]

    out = list(base)
    for i, x in enumerate(a + b, 1):
        x = dict(x)
        x["id"] = f"Y{i:02d}"
        out.append(x)

    assert len(out) == 100, len(out)
    json.dump(out, open(ROOT + "testset_100.json", "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("写出 testset_100.json:", len(out), "题")
    from collections import Counter
    print("来源:", Counter(x["source"] for x in out))
    print("学校数:", len({x["gold_school"] for x in out}))
    print("年份:", Counter(x["gold_year"] for x in out).most_common())


if __name__ == "__main__":
    main()
