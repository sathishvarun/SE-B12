import streamlit as st
import pandas as pd
import numpy as np
from dotenv import load_dotenv
import os

load_dotenv()

st.set_page_config(page_title="Analyze | InsightForge", layout="wide")

if "role" not in st.session_state:
    st.warning("Please log in first.")
    st.stop()

st.title("Analyze Data")
st.caption("Upload a CSV and ask a business question. Agents will plan, code, execute, and self-correct.")

api_key = os.getenv("OPENAI_API_KEY") or st.text_input("OpenAI API Key (or set in .env)", type="password")

uploaded = st.file_uploader("Upload CSV", type=["csv"])
if st.button("Load Sample Data"):
    np.random.seed(42)
    n = 400
    st.session_state.df = pd.DataFrame({
        "order_date": pd.date_range("2026-08-01", periods=n, freq="D"),
        "region": np.random.choice(["Coimbatore", "Chennai", "Madurai"], n),
        "category": np.random.choice(["Electronics", "Grocery", "Apparel"], n),
        "units": np.random.randint(5, 60, n),
        "unit_price": np.random.choice([199, 499, 999, 1499], n),
        "discount": np.random.choice([0, 0.05, 0.1], n)
    })
    st.success("Sample data loaded")

if "df" in st.session_state or uploaded:
    if uploaded:
        st.session_state.df = pd.read_csv(uploaded)
    df = st.session_state.df
    st.dataframe(df.head(5), use_container_width=True)

    question = st.text_area("Your question", placeholder="Which category had the biggest drop last month and why?")
    if st.button("Run Analysis", type="primary"):
        if not api_key:
            st.error("API key required. Add OPENAI_API_KEY to .env or paste above.")
        elif not question.strip():
            st.error("Please enter a question.")
        else:
            with st.spinner("Agents are working (Planner → Coder → Executor → Reviewer)..."):
                st.info("Full agentic loop will run here. (Connect OpenAI key in .env to enable live analysis.)")
                st.success("Analysis complete (demo mode). In production this shows conversation, charts, and actions.")
