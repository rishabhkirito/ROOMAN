import streamlit as st
import json
import os
import time
from datetime import datetime

# --- Configuration ---
DB_FILE = "call_db.json"

st.set_page_config(page_title="Reception Dashboard", layout="wide")
st.title("📊 Reception Agent Dashboard")

# Auto-refresh logic
if 'last_refresh' not in st.session_state:
    st.session_state.last_refresh = time.time()

if time.time() - st.session_state.last_refresh > 2:
    st.session_state.last_refresh = time.time()
    st.rerun()

# --- Load Data ---
if os.path.exists(DB_FILE):
    try:
        with open(DB_FILE, 'r') as f:
            logs = json.load(f)
    except:
        logs = []
else:
    logs = []

# --- Display ---
col1, col2 = st.columns([2, 1])

with col1:
    st.subheader("💬 Live Conversation")
    if logs:
        for log in reversed(logs):
            with st.chat_message("user"):
                st.write(log.get("user_transcript", ""))
                st.caption(f"Time: {log.get('timestamp', '')}")
            
            with st.chat_message("assistant"):
                st.write(log.get("ai_response", ""))
    else:
        st.info("Waiting for call to start...")

with col2:
    st.subheader("📈 Stats")
    st.metric("Total Turns", len(logs))
    if logs:
        last_call = logs[-1]
        st.text(f"Last Activity: {last_call.get('timestamp', '')}")

st.markdown("---")
st.caption("Run `python phone_call.py` in a terminal to start the voice agent.")
