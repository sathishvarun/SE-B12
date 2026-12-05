import streamlit as st

st.set_page_config(page_title="Admin | InsightForge", layout="wide")

if st.session_state.get("role") != "admin":
    st.error("Admin access only.")
    st.stop()

st.title("Admin Panel")
st.caption("System overview and user management")

col1, col2, col3 = st.columns(3)
col1.metric("Total Users", "18")
col2.metric("Analyses Today", "47")
col3.metric("Active Sessions", "6")

st.markdown("### Users")
st.dataframe({
    "Username": ["admin", "user", "demo2"],
    "Role": ["admin", "user", "user"],
    "Last Login": ["2026-12-05", "2026-12-05", "2026-12-04"]
}, use_container_width=True)

st.markdown("### System")
st.info("In a full production version this connects to a database, manages real users, billing, and usage limits.")
