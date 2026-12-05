import streamlit as st

st.set_page_config(page_title="History | InsightForge", layout="wide")

if "role" not in st.session_state:
    st.warning("Please log in first.")
    st.stop()

st.title("My Analyses")
st.caption("Past questions and results")

st.dataframe({
    "Date": ["2026-12-05", "2026-12-04"],
    "Question": ["Revenue drop analysis", "Regional performance"],
    "Result Summary": ["Electronics dropped 28% — South region main driver", "Chennai leading in Apparel"]
}, use_container_width=True)
