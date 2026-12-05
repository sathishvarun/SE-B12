# InsightForge – Self-Correcting Agentic Data Analyst

**Unique concept:** InsightForge is a polished, production-minded Streamlit application that implements a true agentic self-correcting analysis loop (Planner → Coder → Executor → Reviewer).

Unlike generic data chatbots, it specialises in **hidden opportunity mining**: it finds root causes of performance drops or spikes, cross-category patterns, regional anomalies, and then generates prioritised, actionable recommendations with estimated impact. The Reviewer agent forces self-correction until the analysis is solid.

Built for intermediate/advanced learners and real business use (retail, services, marketing data). Professional UI, logging, safe code execution, and clear agent conversation trail.

## Run locally (VS Code / Mac / Windows)

1. Clone the repo and go into the folder:
   ```bash
   git clone https://github.com/sathishvarun/SE-B12.git
   cd SE-B12/InsightForge
   ```
2. Create virtual environment and install:
   ```bash
   python3 -m venv venv
   source venv/bin/activate          # Mac/Linux
   # Windows: venv\Scripts\activate
   pip install -r requirements.txt
   ```
3. Run:
   ```bash
   streamlit run app.py
   ```
4. Enter your OpenAI API key in the sidebar.

## Deploy live

Use Streamlit Community Cloud pointing to this folder path, or any hosting that supports Streamlit.

**Colour concept:** Deep navy + Teal accents, professional SaaS look.
