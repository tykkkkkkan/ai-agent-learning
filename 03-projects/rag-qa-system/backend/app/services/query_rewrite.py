"""查询改写（Multi-Query）：把一个问题改写成 n 个不同问法（给检索用）。

用 DeepSeek（key 运行时从 Hermes config 读，不打印、不落盘）。
用法：
    from app.services.query_rewrite import multi_query
    rewrites = multi_query("华科 2025 计算机复试线多少", n=3)
"""
import json
import os
import re

import requests
import yaml

CFG = r"C:/Users/TYKKKKKK/AppData/Local/hermes/config.yaml"

PROMPT = """你是搜索系统的「查询改写」模块。用户问：{q}

请把它改写成 {n} 个不同的问法，用来做检索：
- 每个都保留原意和关键实体（学校、年份、专业），只是换个说法
- 学校简称要展开成全称（华科→华中科技大学、复旦→复旦大学、深大→深圳大学）
- 口语要变成更书面、完整的问法
- 研究生专业常有两种叫法：考生说「计算机专硕」「软件工程专硕」，招生目录里写的是专业代码 + 学位类别名（如 0854 电子信息、085400 计算机技术、085405 软件工程、081200 计算机科学与技术）。至少一条改写要写出对应的专业代码和学位类别名
- 分数线按学校划的「专业学位类别」走，不是按学院走；问复试线时，改写出专业学位类别名（如 0854 电子信息）
- 一行一个，不要编号，不要解释，只输出这 {n} 行
"""


def _cfg():
    c = yaml.safe_load(open(CFG, encoding="utf-8"))["providers"]["deepseek"]
    return c["api_key"], c["base_url"]


def multi_query(q: str, n: int = 3) -> list[str]:
    """返回 n 条改写问法（不含原问题）；失败返回 []（评测得能看出来）"""
    key, base = _cfg()
    r = requests.post(f"{base}/chat/completions", timeout=90,
                      headers={"Authorization": f"Bearer {key}"},
                      json={"model": "deepseek-flash", "temperature": 0.3, "max_tokens": 1200,
                            "messages": [{"role": "user", "content": PROMPT.format(q=q, n=n)}]})
    r.raise_for_status()
    txt = r.json()["choices"][0]["message"]["content"] or ""
    lines = [re.sub(r"^\s*(\d+[.、)）]|[-•*])\s*", "", x.strip()) for x in txt.splitlines() if x.strip()]
    out = [x for x in lines if x and x != q]
    return out[:n]
