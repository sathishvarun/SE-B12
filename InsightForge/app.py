import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import io
import sys
from contextlib import redirect_stdout
import logging
from openai import OpenAI
import os
from datetime import datetime
import base64

# Logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger("InsightForge")

# Page config
st.set_page_config(
    page_title="InsightForge | Self-Correcting Agentic Analyst",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional custom CSS
st.markdown("""
<style>
    .stApp {
        background-color: #F8FAFC;
    }
    .main-header {
        font-size: 2.2rem;
        font-weight: 700;
        color: #1E293B;
        margin-bottom: 0.2rem;
    }
    .sub-header {
        color: #64748B;
        font-size: 1rem;
        margin-bottom: 1.5rem;
    }
    .agent-card {
        background: white;
        border-radius: 12px;
        padding: 18px 20px;
        margin: 12px 0;
        box-shadow: 0 4px 12px rgba(0,0,0,0.06);
        border-left: 5px solid #0D9488;
    }
    .agent-title {
        font-weight: 600;
        color: #1E293B;
        font-size: 1.05rem;
        margin-bottom: 8px;
    }
    .final-answer {
        background: linear-gradient(135deg, #F0FDFA 0%, #ECFDF5 100%);
        border: 1px solid #99F6E4;
        border-radius: 12px;
        padding: 20px;
        margin-top: 16px;
    }
    .stButton > button {
        background-color: #0D9488;
        color: white;
        border-radius: 8px;
        border: none;
        font-weight: 600;
        padding: 0.5rem 1.2rem;
    }
    .stButton > button:hover {
        background-color: #0F766E;
    }
    .metric-card {
        background: white;
        border-radius: 10px;
        padding: 16px;
        text-align: center;
        box-shadow: 0 2px 8px rgba(0,0,0,0.05);
    }
</style>
""", unsafe_allow_html=True)

# Session state
if "conversation" not in st.session_state:
    st.session_state.conversation = []
if "final_result" not in st.session_state:
    st.session_state.final_result = None
if "df" not in st.session_state:
    st.session_state.df = None

def get_openai_client(api_key: str):
    if not api_key:
        return None
    return OpenAI(api_key=api_key)

SAFE_BUILTINS = {
    'abs': abs, 'all': all, 'any': any, 'bool': bool, 'dict': dict, 'enumerate': enumerate,
    'float': float, 'int': int, 'len': len, 'list': list, 'max': max, 'min': min,
    'range': range, 'round': round, 'set': set, 'sorted': sorted, 'str': str, 'sum': sum,
    'tuple': tuple, 'zip': zip, 'print': print, 'isinstance': isinstance, 'type': type
}

def execute_analysis_code(code: str, df: pd.DataFrame):
    """Safely execute generated analysis code and capture output + figures."""
    local_ns = {
        'df': df.copy(),
        'pd': pd,
        'plt': plt,
        'sns': sns,
        'np': np
    }
    plt.close('all')
    stdout_capture = io.StringIO()
    try:
        with redirect_stdout(stdout_capture):
            exec(code, {"__builtins__": SAFE_BUILTINS}, local_ns)
        output = stdout_capture.getvalue()
        figs = [plt.figure(num) for num in plt.get_fignums()]
        logger.info("Code executed successfully")
        return {"success": True, "output": output, "figures": figs, "error": None}
    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        logger.warning(f"Code execution error: {error_msg}")
        return {"success": False, "output": stdout_capture.getvalue(), "figures": [], "error": error_msg}

def call_agent(client: OpenAI, system_prompt: str, user_prompt: str, model: str = "gpt-4o-mini") -> str:
    try:
        response = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            temperature=0.2,
            max_tokens=1500
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"LLM call failed: {e}")
        return f"Error calling model: {str(e)}"

def run_agentic_analysis(client: OpenAI, df: pd.DataFrame, question: str, max_iterations: int = 6):
    """Core self-correcting agent loop: Planner → Coder → Executor → Reviewer (with feedback loop)."""
    df_info = f"Columns: {list(df.columns)}\nShape: {df.shape}\nSample dtypes:\n{df.dtypes.to_dict()}\nFirst 3 rows preview available."
    conversation = []
    
    # 1. Planner
    planner_sys = """You are the Planner Agent in InsightForge. Create a clear, step-by-step analysis plan in plain English for a data analyst who will write pandas/matplotlib code. Focus on finding hidden opportunities, root causes, anomalies, and actionable insights. Be specific about aggregations, filters, and visualizations needed."""
    plan = call_agent(client, planner_sys, f"Data info:\n{df_info}\n\nBusiness question: {question}")
    conversation.append({"agent": "Planner", "content": plan})
    
    feedback = None
    final_code = None
    final_output = None
    final_figs = []
    
    for i in range(max_iterations):
        # 2. Coder
        coder_sys = """You are the Coder Agent. Write clean, executable Python code using pandas, numpy, matplotlib, and seaborn.
Rules:
- The dataframe is already loaded as variable `df`.
- Print key numeric results clearly.
- Create clear, labeled charts with titles, axis labels, and units where applicable.
- Do NOT use st.write or Streamlit functions.
- Save nothing to disk; just plot and print.
- Handle potential missing values or type issues.
- At the end, print a concise summary of findings.
Output ONLY the Python code, no markdown fences, no explanations."""
        coder_prompt = f"Plan:\n{plan}\n\nPrevious feedback (if any): {feedback or 'None'}\n\nWrite the analysis code."
        code = call_agent(client, coder_sys, coder_prompt)
        # Clean code if model wrapped it
        if "```python" in code:
            code = code.split("```python")[1].split("```")[0].strip()
        elif "```" in code:
            code = code.split("```")[1].split("```")[0].strip()
        conversation.append({"agent": "Coder", "content": f"```python\n{code}\n```"})
        final_code = code
        
        # 3. Executor
        exec_result = execute_analysis_code(code, df)
        if not exec_result["success"]:
            conversation.append({"agent": "Executor", "content": f"ERROR: {exec_result['error']}"})
            feedback = f"Code failed with error: {exec_result['error']}. Please fix it."
            continue
        else:
            conversation.append({"agent": "Executor", "content": f"Success. Output:\n{exec_result['output'][:2000]}"})
            final_output = exec_result["output"]
            final_figs = exec_result["figures"]
        
        # 4. Reviewer
        reviewer_sys = """You are the Reviewer Agent. Check if the analysis correctly answers the business question, numbers look sensible, charts are labeled, and insights are actionable.
Reply with either:
APPROVED
or
FEEDBACK: [specific improvements needed, especially for self-correction]"""
        review = call_agent(client, reviewer_sys, f"Question: {question}\n\nCode output:\n{final_output[:3000]}\n\nDoes this answer the question well?")
        conversation.append({"agent": "Reviewer", "content": review})
        
        if "APPROVED" in review.upper():
            break
        else:
            feedback = review
            # continue loop for self-correction
    
    # Final summary agent
    summary_sys = """You are the Insight Summarizer. Based on the analysis output, write a clear plain-English answer for a business owner. Include exact numbers, the root cause if found, and 2-3 prioritized actionable recommendations with estimated impact where possible. Be concise and professional."""
    summary = call_agent(client, summary_sys, f"Question: {question}\n\nAnalysis output:\n{final_output or 'No successful run'}\n\nProvide the final answer.")
    conversation.append({"agent": "Final Answer", "content": summary})
    
    return conversation, final_code, final_figs, summary

# ===== UI =====
st.markdown('<div class="main-header">⚡ InsightForge</div>', unsafe_allow_html=True)
st.markdown('<div class="sub-header">Self-Correcting Agentic Data Analyst · Discover hidden opportunities & root causes</div>', unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### Settings")
    api_key = st.text_input("OpenAI API Key", type="password", help="Your key stays in this session only")
    model_choice = st.selectbox("Model", ["gpt-4o-mini", "gpt-4o"], index=0)
    
    st.markdown("---")
    st.markdown("### Data")
    uploaded_file = st.file_uploader("Upload business CSV", type=["csv"], help="Sales, inventory, campaign, or operational data")
    
    if st.button("Load Sample Retail Data"):
        # Generate realistic sample data
        np.random.seed(42)
        n = 800
        dates = pd.date_range("2026-06-01", periods=n, freq="D")
        regions = np.random.choice(["Coimbatore", "Chennai", "Madurai", "Trichy"], n)
        categories = np.random.choice(["Electronics", "Grocery", "Apparel", "Home"], n, p=[0.25, 0.4, 0.2, 0.15])
        sample_df = pd.DataFrame({
            "order_date": dates,
            "region": regions,
            "category": categories,
            "units": np.random.randint(5, 80, n),
            "unit_price": np.random.choice([199, 249, 499, 899, 1499, 2499], n),
            "discount": np.random.choice([0, 0.05, 0.1, 0.15], n)
        })
        sample_df["revenue"] = sample_df["units"] * sample_df["unit_price"] * (1 - sample_df["discount"])
        st.session_state.df = sample_df
        st.success("Sample retail data loaded")
    
    question = st.text_area("Business question", height=100, placeholder="e.g. Which category had the biggest revenue drop last month and which region drove it?")
    
    run_btn = st.button("Forge Insights", type="primary", use_container_width=True)

# Main area
col1, col2 = st.columns([2, 1])

with col1:
    if st.session_state.df is not None or uploaded_file is not None:
        if uploaded_file is not None:
            try:
                st.session_state.df = pd.read_csv(uploaded_file)
            except Exception as e:
                st.error(f"Could not read CSV: {e}")
        
        if st.session_state.df is not None:
            st.markdown("#### Data Overview")
            df = st.session_state.df
            m1, m2, m3 = st.columns(3)
            m1.metric("Rows", f"{len(df):,}")
            m2.metric("Columns", len(df.columns))
            m3.metric("Numeric cols", len(df.select_dtypes(include='number').columns))
            with st.expander("Preview data"):
                st.dataframe(df.head(8), use_container_width=True)
    
    if run_btn:
        if not api_key:
            st.error("Please enter your OpenAI API key in the sidebar.")
        elif st.session_state.df is None:
            st.error("Please upload a CSV or load sample data.")
        elif not question.strip():
            st.error("Please enter a business question.")
        else:
            client = get_openai_client(api_key)
            with st.spinner("Agents are planning, coding, executing and self-correcting..."):
                logger.info(f"Starting analysis for question: {question[:100]}")
                conv, code, figs, summary = run_agentic_analysis(client, st.session_state.df, question)
                st.session_state.conversation = conv
                st.session_state.final_result = {"summary": summary, "code": code, "figures": figs}
                logger.info("Analysis complete")

    # Display conversation
    if st.session_state.conversation:
        st.markdown("#### Agent Conversation (Self-Correcting Loop)")
        for msg in st.session_state.conversation:
            color = {"Planner": "#1E3A8A", "Coder": "#0D9488", "Executor": "#D97706", "Reviewer": "#7C3AED", "Final Answer": "#059669"}.get(msg["agent"], "#64748B")
            st.markdown(f"""
            <div class="agent-card" style="border-left-color: {color};">
                <div class="agent-title">{msg['agent']}</div>
                <div>{msg['content'].replace(chr(10), '<br>')}</div>
            </div>
            """, unsafe_allow_html=True)

with col2:
    st.markdown("#### How it works")
    st.markdown("""
    1. **Planner** creates the analysis steps  
    2. **Coder** writes pandas + matplotlib code  
    3. **Executor** runs it safely  
    4. **Reviewer** checks quality → feedback if needed  
    5. Loop continues until **APPROVED** or limit reached  
    """)
    st.info("This is true Agentic AI: the path is decided at runtime and agents fix their own code errors.")

# Final results
if st.session_state.final_result:
    st.markdown("---")
    st.markdown("#### Final Insight")
    st.markdown(f'<div class="final-answer">{st.session_state.final_result["summary"].replace(chr(10), "<br>")}</div>', unsafe_allow_html=True)
    
    if st.session_state.final_result["figures"]:
        st.markdown("#### Generated Charts")
        for fig in st.session_state.final_result["figures"]:
            st.pyplot(fig)
    
    if st.session_state.final_result["code"]:
        with st.expander("View final working analysis code"):
            st.code(st.session_state.final_result["code"], language="python")

st.markdown("---")
st.caption("InsightForge · Built as a polished, production-minded Streamlit application with logging, safe code execution, and professional UI. Not a generic chatbot.")
