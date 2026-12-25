import requests
import streamlit as st

st.set_page_config(page_title="CV RAG Assistant", page_icon="🤖")


def secret(name):
    try:
        return st.secrets[name]
    except Exception:
        return ""


def ask(url, key, question):
    r = requests.post(url.rstrip("/") + "/ask", json={"question": question},
                      headers={"x-api-key": key, "ngrok-skip-browser-warning": "1"}, timeout=180)
    r.raise_for_status()
    return r.json()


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

chat, talk = st.tabs(["💬 Chat with the CV", "🔁 Model to model"])

with chat:
    history = st.session_state.setdefault("history", [])
    for role, text in history:
        st.chat_message(role).write(text)
    if question := st.chat_input("Ask about the CV..."):
        st.chat_message("user").write(question)
        try:
            with st.spinner("Thinking..."):
                data = ask(url, key, question)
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
                    a = ask(url, key, msg)["answer"]
                st.chat_message("assistant").write(f"**Model A:** {a}")
                if not peer and i == turns - 1:
                    break
                with st.spinner("Model B..."):
                    if peer:
                        msg = ask(peer, peer_key, a)["answer"]
                    else:
                        msg = ask(url, key, "Act as a job interviewer. Ask one short follow-up "
                                  f"question about this answer, and nothing else: {a}")["answer"]
                st.chat_message("user").write(f"**Model B:** {msg}")
        except Exception as e:
            st.error(f"API error: {e}")
