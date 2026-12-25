import requests
import streamlit as st

st.set_page_config(page_title="CV RAG Assistant", page_icon="🤖")


def secret(name):
    try:
        return st.secrets[name]
    except Exception:
        return ""


def post(url, key, path, headers=None, **kwargs):
    headers = {"x-api-key": key, "ngrok-skip-browser-warning": "1", **(headers or {})}
    r = requests.post(url.rstrip("/") + path, headers=headers, timeout=180, **kwargs)
    if not r.ok:
        raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
    return r.json()


def ask(url, key, question, cv_id=""):
    body = {"question": question}
    if cv_id:
        body["cv_id"] = cv_id
    return post(url, key, "/ask", json=body)


with st.sidebar:
    st.header("Settings")
    url = st.text_input("My model API (ngrok URL)", secret("API_URL"))
    typed = st.text_input("API key (empty = use saved key)", type="password")
    # The saved key is only sent to the saved URL
    key = typed or (secret("API_KEY") if url == secret("API_URL") else "")
    peer = st.text_input("Other model API (optional)")
    peer_key = st.text_input("Other model key", type="password")

st.title("🤖 CV RAG Assistant")
st.caption("Mistral-7B + FAISS, served from Kaggle through ngrok")
if not url:
    st.info("Paste your ngrok URL in the sidebar to start.")
    st.stop()

cv = st.file_uploader("Upload a CV (PDF)", type="pdf")
if not cv:
    st.info("Upload a CV to start.")
    st.stop()

file_id = (url, cv.getvalue())
if st.session_state.get("file_id") != file_id:
    try:
        with st.spinner("Reading the CV..."):
            res = post(url, key, "/upload", data=cv.getvalue(),
                       headers={"Content-Type": "application/pdf"})
    except Exception as e:
        st.error(f"Upload failed: {e}")
        st.stop()
    st.session_state.update(file_id=file_id, cv_id=res["cv_id"], history=[])
cv_id = st.session_state["cv_id"]

chat, talk = st.tabs(["💬 Chat with the CV", "🔁 Model to model"])

with chat:
    history = st.session_state.setdefault("history", [])
    for role, text in history:
        st.chat_message(role).write(text)
    if question := st.chat_input("Ask about the CV..."):
        st.chat_message("user").write(question)
        try:
            with st.spinner("Thinking..."):
                data = ask(url, key, question, cv_id)
            st.chat_message("assistant").write(data["answer"])
            with st.expander("Sources from the CV"):
                for s in data.get("sources", []):
                    st.text(s)
            history += [("user", question), ("assistant", data["answer"])]
        except Exception as e:
            st.error(f"API error: {e}")

with talk:
    st.write("With no second API, your model also plays the interviewer.")
    msg = st.text_input("First message", "What are the candidate's main skills?")
    turns = st.slider("Rounds", 1, 5, 2)
    if st.button("Start conversation"):
        try:
            st.chat_message("user").write(msg)
            for i in range(turns):
                with st.spinner("Model A..."):
                    a = ask(url, key, msg, cv_id)["answer"]
                st.chat_message("assistant").write(f"**Model A:** {a}")
                if not peer and i == turns - 1:
                    break
                with st.spinner("Model B..."):
                    if peer:
                        msg = ask(peer, peer_key, a)["answer"]
                    else:
                        msg = ask(url, key, "Act as a job interviewer. Ask one short follow-up "
                                  f"question about this answer, and nothing else: {a}", cv_id)["answer"]
                st.chat_message("user").write(f"**Model B:** {msg}")
        except Exception as e:
            st.error(f"API error: {e}")
