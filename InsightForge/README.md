# InsightForge – SaaS-style Agentic Data Analyst

Proper multi-user product structure (not a single-page demo).

## What this is
- Login screen
- Role-based access (Admin vs User)
- Sidebar menus
- Dashboard, Analyze, History pages
- Admin panel
- Modern professional colour system (indigo primary, clean light background)

## Colour concept
- Primary: Indigo `#4F46E5`
- Background: Soft `#F8FAFC`
- Cards: White with subtle borders
- Sidebar: Deep slate `#0F172A`
- Text: `#0F172A`

## Run locally (VS Code / Mac)
1. Copy `.env.example` to `.env` and add your OpenAI key.
2. 
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

## Demo logins
- Admin: `admin` / `admin123`
- User: `user` / `user123`

## Structure
```
InsightForge/
├── app.py                 # Login + home
├── pages/
│   ├── 1_Dashboard.py
│   ├── 2_Analyze.py
│   ├── 3_History.py
│   └── 4_Admin.py
├── .streamlit/config.toml
├── .env.example
├── requirements.txt
└── README.md
```

Next steps you can ask for: real database auth, full agent loop wired in, billing, better charts, dark mode, etc.
