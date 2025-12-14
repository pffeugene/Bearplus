import os

import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")

st.set_page_config(page_title="App UI", layout="centered")
st.title("Streamlit UI")

st.write("Backend base URL:")
st.code(BACKEND_URL)

col1, col2 = st.columns(2)

with col1:
    if st.button("Check backend /healthz", use_container_width=True):
        try:
            r = requests.get(f"{BACKEND_URL}/healthz", timeout=3)
            st.success(f"{r.status_code}: {r.json()}")
        except Exception as e:
            st.error(f"Backend unreachable: {e}")

with col2:
    if st.button("Open backend docs URL", use_container_width=True):
        st.write(f"{BACKEND_URL}/docs")

st.divider()

st.subheader("Useful URLs via Nginx")
st.markdown(
    """
- UI: `https://localhost/`
- API (proxied): `https://localhost/api/`
- API health: `https://localhost/api/healthz`
- Backend docs: `https://localhost/api/docs`
- Prometheus: `https://localhost/prometheus/`
- Grafana: `https://localhost/grafana/`
"""
)
