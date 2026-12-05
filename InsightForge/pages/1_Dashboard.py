import streamlit as st

st.set_page_config(page_title="Dashboard | InsightForge", layout="wide")

if "role" not in st.session_state:
    st.warning("Please log in first.")
    st.stop()

st.title("Dashboard")
st.caption(f"Logged in as {st.session_state.get('name')} ({st.session_state.get('role')})")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Analyses Run", "12", "+3 this week")
col2.metric("Data Files", "4")
col3.metric("Avg. Response Time", "28s")
col4.metric("Success Rate", "94%")

st.markdown("### Recent Activity")
st.dataframe({
    "Date": ["2026-12-05", "2026-12-04", "2026-12-03"],
    "Question": ["Biggest revenue drop last month?", "Top products by region", "Discount impact on Electronics"],
    "Status": ["Completed", "Completed", "Completed"]
}, use_container_width=True)
