import io
from datetime import datetime
import pandas as pd
from reportlab.lib.pagesizes import LETTER
from reportlab.pdfgen import canvas
from reportlab.lib.units import inch

def export_statement_pdf(client_name: str, df: pd.DataFrame) -> bytes:
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=LETTER)
    width, height = LETTER
    c.setFont("Helvetica-Bold", 14)
    c.drawString(1*inch, height - 1*inch, f"Statement for {client_name}")
    c.setFont("Helvetica", 10)
    c.drawString(1*inch, height - 1.2*inch, f"As of: {datetime.today().strftime('%Y-%m-%d')}")
    y = height - 1.6*inch
    headers = ["Invoice ID","Invoice Date","Due Date","Amount","Applied Pay","Applied Cred","Defect Cred","Outstanding"]
    col_widths = [1.0,0.9,0.9,0.9,0.9,0.9,0.9,1.0]
    c.setFont("Helvetica-Bold", 9)
    x = 0.7*inch
    for h, w in zip(headers, col_widths):
        c.drawString(x, y, h); x += w*inch
    y -= 0.18*inch; c.setFont("Helvetica", 9)
    total = 0.0
    for _, r in df.iterrows():
        x = 0.7*inch
        row = [r.get("invoice_id",""), str(r.get("invoice_date",""))[:10], str(r.get("due_date",""))[:10] if "due_date" in df.columns else "",
               f"{float(r.get('invoice_amount',0)):,.2f}", f"{float(r.get('applied_payments',0)):,.2f}", f"{float(r.get('applied_credits',0)):,.2f}",
               f"{float(r.get('defect_credit_amount',0)):,.2f}", f"{float(r.get('outstanding',0)):,.2f}"]
        total += float(r.get("outstanding",0) or 0)
        for cell, w in zip(row, col_widths):
            c.drawString(x, y, str(cell)); x += w*inch
        y -= 0.18*inch
        if y < 1.0*inch: c.showPage(); y = height - 1.0*inch
    c.setFont("Helvetica-Bold", 10); c.drawString(0.7*inch, y-0.1*inch, f"Total Outstanding: {total:,.2f}")
    c.showPage(); c.save(); buffer.seek(0); return buffer.getvalue()

def export_statement_excel(client_name: str, df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name=f"Statement_{client_name}", index=False)
    buf.seek(0); return buf.getvalue()

def export_statement_csv(client_name: str, df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False).encode("utf-8")

def export_aging_excel(inv_df: pd.DataFrame) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        inv_df.to_excel(writer, sheet_name="Aging", index=False)
        aging = inv_df[inv_df["outstanding"]>0].groupby(["client_name","aging_bucket"])["outstanding"].sum().unstack(fill_value=0)
        aging.to_excel(writer, sheet_name="Summary")
    buf.seek(0); return buf.getvalue()

def export_aging_csv(inv_df: pd.DataFrame) -> bytes:
    return inv_df.to_csv(index=False).encode("utf-8")
