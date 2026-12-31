"""Streamlit 前端：聊天式问答（调 FastAPI /api/ask）。

运行（先起后端 uvicorn 8000）：
    PYTHONPATH= backend/.venv/Scripts/python.exe -m streamlit run frontend/app.py
"""
import requests
import streamlit as st

API_URL = "http://localhost:8000/api/ask"
MAX_Q = 200
EXAMPLES = [
    "复旦大学 2025 年计算机专硕复试线是多少？",
    "浙江大学 2025 年软件工程专硕招多少人？",
    "南京林业大学 2025 年计算机专硕考什么科目？",
]

st.set_page_config(page_title="考研招生信息问答", page_icon="🎓")
st.title("🎓 考研院校招生信息问答")
st.caption("问分数线、招生人数、考试科目…… 答案带引用 [n]，出处可以点开核对原文")

if "history" not in st.session_state:
    st.session_state.history = []
if "messages" not in st.session_state:
    st.session_state.messages = []


def ask_api(q: str) -> dict:
    r = requests.post(API_URL, json={"question": q, "history": st.session_state.history}, timeout=180)
    if r.status_code != 200:
        try:
            detail = r.json().get("detail", r.text)
        except Exception:
            detail = r.text
        raise RuntimeError(detail)
    return r.json()


def slots_line(slots: dict) -> str:
    if not slots:
        return ""
    year = slots.get("year", "未指定")
    if slots.get("year_defaulted"):
        year = f"{year}（按最新年份）"
    return f"**年份** {year} · **学校** {slots.get('school', '未指定')} · **专业** {slots.get('major', '未指定')}"


def render(m: dict):
    with st.chat_message(m["role"]):
        if m.get("slots"):
            st.markdown(slots_line(m["slots"]))
        st.markdown(m["content"])
        if m.get("note"):
            st.caption(m["note"])
        if m.get("sources"):
            with st.expander(f"查看出处 · {len(m['sources'])} 条"):
                for s in m["sources"]:
                    where = " · ".join(x for x in (
                        f"第 {s['page']} 页" if s.get("page") else "",
                        s.get("title_path") or "",
                    ) if x)
                    st.markdown(
                        f"**[{s['index']}] {s.get('school', '')} {s.get('year', '')} {s.get('doc_type', '')}**"
                        + (f"  \n文档：{s['doc_name']}" if s.get("doc_name") else "")
                        + (f"  \n位置：{where}" if where else "")
                        + f"  \n{s.get('snippet', '')}…"
                    )


for msg in st.session_state.messages:
    render(msg)

# 空状态：说一下能查什么 + 3 个示例问题（点一下就填进输入框）
if not st.session_state.messages:
    st.markdown("**可以这样问：** 某所学校、某一年、某个专业的复试分数线 / 招生人数 / 考试科目。")
    cols = st.columns(len(EXAMPLES))
    for col, ex in zip(cols, EXAMPLES):
        if col.button(ex, use_container_width=True):
            st.session_state.pending = ex
            st.rerun()

q = st.chat_input(f"问：复旦 2025 计算机专硕复试线多少？（最多 {MAX_Q} 字）", max_chars=MAX_Q)
if not q:
    q = st.session_state.pop("pending", None)

if q:
    q = q.strip()
    if not q:
        st.warning("先写个问题再问")
    elif len(q) > MAX_Q:
        st.warning(f"最多 {MAX_Q} 字")
    else:
        user_msg = {"role": "user", "content": q}
        st.session_state.messages.append(user_msg)
        render(user_msg)

        with st.spinner("正在查找…"):
            d, err = None, ""
            try:
                d = ask_api(q)
            except Exception as e:
                err = str(e)

        if err:
            bot = {"role": "assistant", "content": f"系统出了点问题，稍后再试。（{err}）"}
            st.session_state.messages.append(bot)
            render(bot)
            if st.button("重试"):
                st.session_state.pending = q
                st.session_state.messages = st.session_state.messages[:-2]
                st.rerun()
        else:
            note = ""
            if d.get("clarify") == "school":
                note = "（缺学校，先反问——补上校名再问一次）"
            elif d.get("clarify") == "major":
                note = "（命中多个专业，先列候选——把专业代码或学硕 / 专硕补上再问）"
            if d.get("standalone") and d.get("standalone") != q:
                note = f"（理解成：{d['standalone']}）"
            bot = {
                "role": "assistant",
                "content": d.get("answer", ""),
                "sources": d.get("sources", []),
                "slots": d.get("slots"),
                "note": note,
            }
            st.session_state.messages.append(bot)
            render(bot)
            st.session_state.history.append({"q": q, "answer": (d.get("answer") or "")[:200]})
            st.session_state.history = st.session_state.history[-3:]
