import os
import sqlite3
from contextlib import closing
from datetime import date
import pandas as pd
import streamlit as st

from export_utils import export_statement_pdf, export_statement_excel, export_statement_csv
from export_utils import export_aging_excel, export_aging_csv

DB_PATH = os.getenv("DB_PATH", "data.db")

def get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def init_db():
    with closing(get_conn()) as conn, conn:
        with open("schema.sql", "r") as f:
            conn.executescript(f.read())

def list_clients(conn):
    return pd.read_sql_query("SELECT DISTINCT client_name FROM invoices ORDER BY client_name;", conn)["client_name"].tolist()

def calc_aging_bucket(days_past_due):
    if days_past_due <= 0: return "Current"
    if days_past_due <= 30: return "1-30"
    if days_past_due <= 60: return "31-60"
    if days_past_due <= 90: return "61-90"
    return "90+"

def compute_due_date(inv_date, net_terms):
    if not inv_date: return None
    try: ndays = int(str(net_terms).replace("Net","").strip())
    except Exception: ndays = 0
    return pd.to_datetime(inv_date) + pd.to_timedelta(ndays, unit="D")

def get_statement_df(conn, client):
    sql = """
    WITH alloc_pay AS (
      SELECT invoice_id, SUM(amount_applied) AS applied_payments
      FROM applications WHERE type='Payment'
      GROUP BY invoice_id
    ),
    alloc_cred AS (
      SELECT invoice_id, SUM(amount_applied) AS applied_credits
      FROM applications WHERE type='Credit'
      GROUP BY invoice_id
    )
    SELECT i.invoice_id, i.invoice_date, i.net_terms, i.due_date,
           i.client_name, i.invoice_amount,
           COALESCE(ap.applied_payments,0) AS applied_payments,
           COALESCE(ac.applied_credits,0) AS applied_credits,
           COALESCE(i.defect_credit_amount,0) AS defect_credit_amount,
           MAX(0, i.invoice_amount
                       - COALESCE(ap.applied_payments,0)
                       - COALESCE(ac.applied_credits,0)
                       - COALESCE(i.defect_credit_amount,0)) AS outstanding
    FROM invoices i
    LEFT JOIN alloc_pay ap ON ap.invoice_id = i.invoice_id
    LEFT JOIN alloc_cred ac ON ac.invoice_id = i.invoice_id
    WHERE i.client_name = ?
    HAVING outstanding > 0
    ORDER BY i.due_date, i.invoice_date;
    """
    return pd.read_sql_query(sql, conn, params=(client,))

st.set_page_config(page_title="Invoice Tracker", layout="wide")
st.title("Invoice & Payments Tracker (Web MVP)")

with st.sidebar:
    st.header("Setup & Admin")
    if st.button("Initialize/Upgrade Database"):
        init_db()
        st.success("Database initialized / upgraded.")
    st.markdown(f"**DB Path:** `{DB_PATH}`")

tab_dashboard, tab_invoices, tab_payments, tab_credits, tab_alloc, tab_reports = st.tabs(
    ["Dashboard", "Invoices", "Payments", "Credit Notes", "Applications", "Reports"]
)

with tab_invoices:
    st.subheader("Invoices")
    with closing(get_conn()) as conn:
        st.dataframe(pd.read_sql_query("SELECT * FROM invoices ORDER BY invoice_date DESC;", conn), use_container_width=True)
        st.markdown("---")
        st.markdown("### Add / Update Invoice")
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            inv_id = st.text_input("Invoice ID*")
            client_name = st.text_input("Client Name*")
        with col2:
            invoice_date = st.date_input("Invoice Date", value=date.today())
            net_terms = st.selectbox("Net Terms", ["Net 0","Net 15","Net 30","Net 45","Net 60","Net 90"], index=2)
        with col3:
            invoice_amount = st.number_input("Invoice Amount", min_value=0.0, step=0.01, format="%.2f")
            defect_credit_amount = st.number_input("Defect Credit Amount", min_value=0.0, step=0.01, format="%.2f")
        with col4:
            due_date = compute_due_date(invoice_date, net_terms)
            st.write("Due Date:", due_date.date() if due_date is not None else "-")
            if st.button("Save Invoice", type="primary"):
                row = {
                    "invoice_id": inv_id.strip(),
                    "invoice_date": str(invoice_date),
                    "net_terms": net_terms,
                    "due_date": str(due_date.date()) if due_date is not None else None,
                    "client_name": client_name.strip(),
                    "invoice_amount": float(invoice_amount),
                    "defect_credit_amount": float(defect_credit_amount),
                }
                cols = ",".join(row.keys())
                placeholders = ",".join(["?"]*len(row))
                sql = f"INSERT INTO invoices ({cols}) VALUES ({placeholders}) ON CONFLICT(invoice_id) DO UPDATE SET invoice_date=excluded.invoice_date, net_terms=excluded.net_terms, due_date=excluded.due_date, client_name=excluded.client_name, invoice_amount=excluded.invoice_amount, defect_credit_amount=excluded.defect_credit_amount;"
                with closing(get_conn()) as conn2, conn2:
                    conn2.execute(sql, list(row.values()))
                st.success("Saved."); st.experimental_rerun()

        st.markdown("### Delete Invoice")
        del_id = st.text_input("Invoice ID to delete")
        if st.button("Delete Invoice"):
            with closing(get_conn()) as conn2, conn2:
                conn2.execute("DELETE FROM invoices WHERE invoice_id=?;", (del_id.strip(),))
            st.success("Deleted."); st.experimental_rerun()

with tab_payments:
    st.subheader("Payments")
    with closing(get_conn()) as conn:
        st.dataframe(pd.read_sql_query("SELECT * FROM payments ORDER BY payment_date DESC;", conn), use_container_width=True)
        st.markdown("---")
        c1, c2, c3 = st.columns(3)
        with c1:
            payment_id = st.text_input("Payment ID*")
            client_name = st.text_input("Client Name*", key="pay_client")
        with c2:
            payment_date = st.date_input("Payment Date", value=date.today(), key="pay_date")
            payment_amount = st.number_input("Payment Amount", min_value=0.0, step=0.01, format="%.2f", key="pay_amt")
        with c3:
            if st.button("Save Payment", type="primary"):
                row = {"payment_id": payment_id.strip(), "payment_date": str(payment_date), "client_name": client_name.strip(), "payment_amount": float(payment_amount)}
                with closing(get_conn()) as conn2, conn2:
                    conn2.execute("INSERT INTO payments (payment_id, payment_date, client_name, payment_amount) VALUES (?,?,?,?) ON CONFLICT(payment_id) DO UPDATE SET payment_date=excluded.payment_date, client_name=excluded.client_name, payment_amount=excluded.payment_amount;", tuple(row.values()))
                st.success("Saved."); st.experimental_rerun()
        st.markdown("### Delete Payment")
        del_id = st.text_input("Payment ID to delete", key="pay_del")
        if st.button("Delete Payment"):
            with closing(get_conn()) as conn2, conn2:
                conn2.execute("DELETE FROM payments WHERE payment_id=?;", (del_id.strip(),))
            st.success("Deleted."); st.experimental_rerun()

with tab_credits:
    st.subheader("Credit Notes")
    with closing(get_conn()) as conn:
        st.dataframe(pd.read_sql_query("SELECT * FROM credit_notes ORDER BY credit_date DESC;", conn), use_container_width=True)
        st.markdown("---")
        c1, c2, c3 = st.columns(3)
        with c1:
            credit_id = st.text_input("Credit Note ID*")
            cred_client = st.text_input("Client Name*", key="cred_client")
        with c2:
            credit_date = st.date_input("Credit Date", value=date.today(), key="cred_date")
            credit_amount = st.number_input("Credit Amount", min_value=0.0, step=0.01, format="%.2f", key="cred_amt")
        with c3:
            reason = st.text_input("Reason", value="Defective Merchandise")
            if st.button("Save Credit Note", type="primary"):
                row = {"credit_note_id": credit_id.strip(), "credit_date": str(credit_date), "client_name": cred_client.strip(), "credit_amount": float(credit_amount), "reason": reason.strip()}
                with closing(get_conn()) as conn2, conn2:
                    conn2.execute("INSERT INTO credit_notes (credit_note_id, credit_date, client_name, credit_amount, reason) VALUES (?,?,?,?,?) ON CONFLICT(credit_note_id) DO UPDATE SET credit_date=excluded.credit_date, client_name=excluded.client_name, credit_amount=excluded.credit_amount, reason=excluded.reason;", tuple(row.values()))
                st.success("Saved."); st.experimental_rerun()
        st.markdown("### Delete Credit Note")
        del_id = st.text_input("Credit Note ID to delete", key="cred_del")
        if st.button("Delete Credit Note"):
            with closing(get_conn()) as conn2, conn2:
                conn2.execute("DELETE FROM credit_notes WHERE credit_note_id=?;", (del_id.strip(),))
            st.success("Deleted."); st.experimental_rerun()

with tab_alloc:
    st.subheader("Applications (allocate payments/credits to invoices)")
    with closing(get_conn()) as conn:
        st.dataframe(pd.read_sql_query("SELECT * FROM applications ORDER BY application_date DESC;", conn), use_container_width=True)
        st.markdown("---")
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            app_id = st.text_input("Application ID (optional)")
            app_date = st.date_input("Application Date", value=date.today())
        with c2:
            app_client = st.text_input("Client Name*", key="alloc_client")
            app_type = st.selectbox("Type", ["Payment","Credit"], index=0)
        with c3:
            source_id = st.text_input("Source ID (Payment ID or Credit Note ID)*")
            invoice_id = st.text_input("Invoice ID*")
        with c4:
            amount_applied = st.number_input("Amount Applied", min_value=0.0, step=0.01, format="%.2f")
            notes = st.text_input("Notes", value="")
            if st.button("Save Allocation", type="primary"):
                cols = ["application_date","client_name","type","source_id","invoice_id","amount_applied","notes"]
                vals = [str(app_date), app_client.strip(), app_type, source_id.strip(), invoice_id.strip(), float(amount_applied), notes.strip()]
                if app_id.strip():
                    cols.insert(0,"application_id"); vals.insert(0,int(app_id.strip()))
                placeholders = ",".join(["?"]*len(vals))
                sql = f"INSERT INTO applications ({','.join(cols)}) VALUES ({placeholders});"
                with closing(get_conn()) as conn2, conn2:
                    conn2.execute(sql, vals)
                st.success("Saved."); st.experimental_rerun()
        st.markdown("### Delete Allocation")
        del_id = st.text_input("Application ID to delete (if set)", key="alloc_del")
        if st.button("Delete Allocation"):
            with closing(get_conn()) as conn2, conn2:
                conn2.execute("DELETE FROM applications WHERE application_id=?;", (del_id.strip(),))
            st.success("Deleted."); st.experimental_rerun()

with tab_dashboard:
    st.subheader("Dashboard")
    with closing(get_conn()) as conn:
        sql = """
        WITH ap AS (SELECT invoice_id, SUM(amount_applied) AS pay FROM applications WHERE type='Payment' GROUP BY invoice_id),
             ac AS (SELECT invoice_id, SUM(amount_applied) AS cred FROM applications WHERE type='Credit' GROUP BY invoice_id)
        SELECT i.*, COALESCE(ap.pay,0) AS applied_payments, COALESCE(ac.cred,0) AS applied_credits,
               MAX(0, i.invoice_amount - COALESCE(ap.pay,0) - COALESCE(ac.cred,0) - COALESCE(i.defect_credit_amount,0)) AS outstanding
        FROM invoices i
        LEFT JOIN ap ON ap.invoice_id = i.invoice_id
        LEFT JOIN ac ON ac.invoice_id = i.invoice_id;
        """
        inv = pd.read_sql_query(sql, conn)
        if not inv.empty:
            inv["due_date"] = pd.to_datetime(inv["due_date"], errors="coerce")
            inv["days_past_due"] = (pd.Timestamp.today().normalize() - inv["due_date"]).dt.days.fillna(0).clip(lower=0).astype(int)
            inv["aging_bucket"] = inv["days_past_due"].apply(calc_aging_bucket)
            inv["is_open"] = inv["outstanding"] > 0
            open_inv = inv[inv["is_open"]]
            past_due = open_inv[open_inv["days_past_due"] > 0]

            c1, c2, c3 = st.columns(3)
            c1.metric("Open Invoices (count)", len(open_inv))
            c2.metric("Outstanding Amount", f"${open_inv['outstanding'].sum():,.2f}")
            c3.metric("Past Due Amount", f"${past_due['outstanding'].sum():,.2f}")

            st.markdown("### Aging Summary")
            aging = open_inv.groupby("aging_bucket")["outstanding"].agg(["count","sum"]).reindex(["Current","1-30","31-60","61-90","90+"], fill_value=0)
            st.dataframe(aging, use_container_width=True)
        else:
            st.info("No invoices yet.")

with tab_reports:
    st.subheader("Reports & Exports")
    with closing(get_conn()) as conn:
        clients = list_clients(conn)
    client = st.selectbox("Client for Statement", [""] + clients)
    col1, col2, col3 = st.columns(3)
    if client:
        with closing(get_conn()) as conn:
            df_stmt = get_statement_df(conn, client)
        st.write("Open Invoices for:", client)
        st.dataframe(df_stmt, use_container_width=True)
        with col1:
            if st.button("Export Statement - PDF"):
                pdf_bytes = export_statement_pdf(client, df_stmt)
                st.download_button("Download PDF", data=pdf_bytes, file_name=f"statement_{client}.pdf", mime="application/pdf")
        with col2:
            if st.button("Export Statement - Excel"):
                xls_bytes = export_statement_excel(client, df_stmt)
                st.download_button("Download XLSX", data=xls_bytes, file_name=f"statement_{client}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with col3:
            if st.button("Export Statement - CSV"):
                csv_bytes = export_statement_csv(client, df_stmt)
                st.download_button("Download CSV", data=csv_bytes, file_name=f"statement_{client}.csv", mime="text/csv")

    st.markdown("---")
    st.markdown("### Global Aging Report (All Clients)")
    with closing(get_conn()) as conn:
        sql = """
        WITH ap AS (SELECT invoice_id, SUM(amount_applied) AS pay FROM applications WHERE type='Payment' GROUP BY invoice_id),
             ac AS (SELECT invoice_id, SUM(amount_applied) AS cred FROM applications WHERE type='Credit' GROUP BY invoice_id)
        SELECT i.client_name, i.invoice_id, i.invoice_date, i.due_date, i.invoice_amount,
               COALESCE(ap.pay,0) AS applied_payments, COALESCE(ac.cred,0) AS applied_credits,
               COALESCE(i.defect_credit_amount,0) AS defect_credit_amount,
               MAX(0, i.invoice_amount - COALESCE(ap.pay,0) - COALESCE(ac.cred,0) - COALESCE(i.defect_credit_amount,0)) AS outstanding
        FROM invoices i
        LEFT JOIN ap ON ap.invoice_id = i.invoice_id
        LEFT JOIN ac ON ac.invoice_id = i.invoice_id;
        """
        inv = pd.read_sql_query(sql, conn)
    if not inv.empty:
        inv["due_date"] = pd.to_datetime(inv["due_date"], errors="coerce")
        inv["days_past_due"] = (pd.Timestamp.today().normalize() - inv["due_date"]).dt.days.fillna(0).clip(lower=0).astype(int)
        inv["aging_bucket"] = inv["days_past_due"].apply(calc_aging_bucket)
        st.dataframe(inv, use_container_width=True)
        col1, col2 = st.columns(2)
        with col1:
            if st.button("Export Aging - Excel"):
                xls_bytes = export_aging_excel(inv)
                st.download_button("Download Aging.xlsx", data=xls_bytes, file_name="aging_report.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        with col2:
            if st.button("Export Aging - CSV"):
                csv_bytes = export_aging_csv(inv)
                st.download_button("Download Aging.csv", data=csv_bytes, file_name="aging_report.csv", mime="text/csv")
    else:
        st.info("No invoices yet.")
