# Invoice Tracker Web App (MVP)

Multi-user web app (Streamlit + SQLite) for invoices, payments, credit notes, and allocations. Includes:
- Net terms and due dates
- Aging buckets, dashboard
- Line-by-line allocations (Applications)
- Exports: **PDF/Excel/CSV** for client statements; **Excel/CSV** for aging report

## Run locally

```bash
cd invoice_webapp_mvp
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Use the sidebar button **Initialize/Upgrade Database** on first run.
