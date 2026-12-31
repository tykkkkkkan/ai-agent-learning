"""Streamlit 前端：聊天式问答（调 FastAPI /api/ask）。

运行（先起后端 uvicorn 8000）：
    PYTHONPATH= backend/.venv/Scripts/python.exe -m streamlit run frontend/app.py
"""
import requests
import streamlit as st

API_URL = "http://localhost:8000/api/ask"

st.set_page_config(page_title="考研招生信息问答", page_icon="🎓")
st.title("🎓 考研院校招生信息问答")
st.caption("问分数线、招生人数、报考条件…… 答案带引用 [n]，出处可展开核对")

if "history" not in st.session_state:
    st.session_state.history = []
if "messages" not in st.session_state:
    st.session_state.messages = []


def render(m):
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("note"):
            st.caption(m["note"])
        if m.get("sources"):
            with st.expander("出处（点开看原文片段）"):
                for s in m["sources"]:
                    st.markdown(f"**[{s['index']}] {s['school']} {s['year']} {s['doc_type']}** — {s['snippet']}…")


for msg in st.session_state.messages:
    render(msg)

q = st.chat_input("问：复旦 2025 计算机专硕复试线多少？")
if q:
    user_msg = {"role": "user", "content": q}
    st.session_state.messages.append(user_msg)
    render(user_msg)

    try:
        r = requests.post(API_URL, json={"question": q, "history": st.session_state.history}, timeout=180)
        d = r.json()
    except Exception as e:
        d = {"found": False, "answer": f"接口出错：{e}", "sources": []}

    note = ""
    if d.get("standalone") and d.get("standalone") != q:
        note = f"（理解成：{d['standalone']}）"

    bot = {"role": "assistant", "content": d.get("answer", ""), "sources": d.get("sources", []), "note": note}
    st.session_state.messages.append(bot)
    render(bot)
    st.session_state.history.append({"q": q, "answer": (d.get("answer") or "")[:200]})
    st.session_state.history = st.session_state.history[-3:]
