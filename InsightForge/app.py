import streamlit as st
from dotenv import load_dotenv
import os
import streamlit_authenticator as stauth
from streamlit_authenticator.utilities.hasher import Hasher

load_dotenv()

st.set_page_config(
    page_title="InsightForge",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Premium modern SaaS styling
st.markdown("""
<style>
    .stApp { background-color: #F8FAFC; }
    .main-header {
        font-size: 2.4rem;
        font-weight: 700;
        color: #0F172A;
        letter-spacing: -0.5px;
    }
    .sub-header { color: #64748B; font-size: 1.05rem; margin-bottom: 1.5rem; }
    .card {
        background: white;
        border-radius: 16px;
        padding: 24px;
        box-shadow: 0 1px 3px rgba(15,23,42,0.08), 0 4px 12px rgba(15,23,42,0.04);
        border: 1px solid #E2E8F0;
    }
    .stButton > button {
        background-color: #4F46E5;
        color: white;
        border-radius: 10px;
        border: none;
        font-weight: 600;
        padding: 0.6rem 1.4rem;
    }
    .stButton > button:hover { background-color: #4338CA; }
    div[data-testid="stSidebar"] { background-color: #0F172A; }
    div[data-testid="stSidebar"] * { color: #E2E8F0 !important; }
</style>
""", unsafe_allow_html=True)

# Credentials with pre-hashed passwords (compatible with streamlit-authenticator 0.4.x)
credentials = {
    'usernames': {
        'admin': {
            'email': 'admin@insightforge.app',
            'name': 'Admin User',
            'password': Hasher.hash('admin123'),
            'role': 'admin'
        },
        'user': {
            'email': 'user@insightforge.app',
            'name': 'Demo User',
            'password': Hasher.hash('user123'),
            'role': 'user'
        }
    }
}

cookie_config = {
    'expiry_days': 30,
    'key': os.getenv('SECRET_KEY', 'insightforge-demo-key-change-me'),
    'name': 'insightforge_auth'
}

authenticator = stauth.Authenticate(
    credentials,
    cookie_config['name'],
    cookie_config['key'],
    cookie_config['expiry_days'],
    auto_hash=False  # we already hashed
)

# Login (new API style)
try:
    authenticator.login(location='main')
except Exception as e:
    st.error(f"Login error: {e}")

if st.session_state.get("authentication_status"):
    username = st.session_state.get("username")
    name = st.session_state.get("name")
    role = credentials['usernames'][username].get('role', 'user')

    st.session_state['role'] = role
    st.session_state['name'] = name
    st.session_state['username'] = username

    with st.sidebar:
        st.markdown(f"### Welcome, {name}")
        st.caption(f"Role: {role.capitalize()}")
        authenticator.logout('Logout', 'sidebar')
        st.markdown("---")
        st.page_link("app.py", label="Home", icon="🏠")
        st.page_link("pages/1_Dashboard.py", label="Dashboard", icon="📊")
        st.page_link("pages/2_Analyze.py", label="Analyze Data", icon="✦")
        st.page_link("pages/3_History.py", label="My Analyses", icon="📁")
        if role == "admin":
            st.markdown("---")
            st.page_link("pages/4_Admin.py", label="Admin Panel", icon="⚙️")

    st.markdown('<div class="main-header">Welcome to InsightForge</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Ask questions in plain English. Agents plan, code, run, and self-correct until the answer is solid.</div>', unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown('<div class="card"><h3>Upload Data</h3><p>Any business CSV — sales, inventory, campaigns, ops.</p></div>', unsafe_allow_html=True)
    with col2:
        st.markdown('<div class="card"><h3>Ask Anything</h3><p>Natural language questions. Agents handle the rest.</p></div>', unsafe_allow_html=True)
    with col3:
        st.markdown('<div class="card"><h3>Get Actions</h3><p>Clear answers + prioritized recommendations with impact.</p></div>', unsafe_allow_html=True)

    st.markdown("---")
    st.success(f"You are logged in as **{role}**. Use the sidebar to navigate.")

elif st.session_state.get("authentication_status") is False:
    st.error('Username or password is incorrect')
elif st.session_state.get("authentication_status") is None:
    st.markdown('<div class="main-header">✦ InsightForge</div>', unsafe_allow_html=True)
    st.markdown('<div class="sub-header">Self-correcting agentic analyst for business data</div>', unsafe_allow_html=True)
    st.info("Demo credentials: **admin / admin123** or **user / user123**")
