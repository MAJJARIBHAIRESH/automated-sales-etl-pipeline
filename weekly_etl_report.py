import os, smtplib, sqlite3
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
import pandas as pd

try:
    df = pd.read_csv("data/sales.csv", encoding="utf-8")
except UnicodeDecodeError:
    df = pd.read_csv("data/sales.csv", encoding="latin1")

df.columns = [c.strip() for c in df.columns]
col_map = {c.lower(): c for c in df.columns}

# 1. Extract Sales
if "Sales" in df.columns:
    sales_s = pd.to_numeric(df["Sales"].astype(str).str.replace(r"[^\d.-]", "", regex=True), errors="coerce").fillna(0)
else:
    sales_s = pd.Series(0.0, index=df.index)
    for cand in ["discounted_price", "sales", "amount", "price", "revenue", "total"]:
        if cand in col_map:
            sales_s = pd.to_numeric(df[col_map[cand]].astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce").fillna(0)
            break

# 2. Extract Profit / Margin
if "Profit" in df.columns:
    profit_s = pd.to_numeric(df["Profit"].astype(str).str.replace(r"[^\d.-]", "", regex=True), errors="coerce").fillna(0)
elif "actual_price" in col_map:
    actual_s = pd.to_numeric(df[col_map["actual_price"]].astype(str).str.replace(r"[^\d.]", "", regex=True), errors="coerce").fillna(0)
    profit_s = (actual_s - sales_s).round(2)
else:
    profit_s = pd.Series(0.0, index=df.index)

# 3. Extract Category
if "Category" in df.columns:
    cat_s = df["Category"].astype(str).str.split("|").str[0].str.strip()
else:
    cat_s = pd.Series("General", index=df.index)
    for cand in ["category", "product_category", "department", "type"]:
        if cand in col_map:
            cat_s = df[col_map[cand]].astype(str).str.split("|").str[0].str.strip()
            break

# 4. Deduplicate safely
if "Order ID" in df.columns:
    subset_cols = ["Order ID", "Product ID"] if "Product ID" in df.columns else ["Order ID"]
    df = df.drop_duplicates(subset=subset_cols)
elif "product_id" in col_map:
    df = df.drop_duplicates(subset=[col_map["product_id"]])

clean_df = pd.DataFrame({
    "Category": cat_s.loc[df.index],
    "Sales": sales_s.loc[df.index],
    "Profit": profit_s.loc[df.index],
})

prev_rows = len(pd.read_csv("data/cleaned_sales.csv")) if Path("data/cleaned_sales.csv").exists() else 0
clean_df.to_csv("data/cleaned_sales.csv", index=False)
new_rows = max(0, len(clean_df) - prev_rows)

conn = sqlite3.connect(":memory:")
clean_df.to_sql("sales", conn, index=False, if_exists="replace")
kpis = pd.read_sql("SELECT COUNT(*) AS total_orders, ROUND(SUM(Sales), 2) AS total_revenue, ROUND(SUM(Profit), 2) AS total_profit FROM sales", conn).iloc[0]
cat_summary = pd.read_sql("SELECT Category, COUNT(*) AS Orders, ROUND(SUM(Sales), 2) AS Revenue, ROUND(SUM(Profit), 2) AS Profit FROM sales GROUP BY Category ORDER BY Revenue DESC LIMIT 10", conn)
conn.close()

sender = os.getenv("SMTP_EMAIL", "").strip()
password = os.getenv("SMTP_APP_PASSWORD", "").strip()
recipient = os.getenv("REPORT_RECIPIENT_EMAIL", "").strip() or sender

if sender and password:
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Automated Sales ETL Report ({datetime.now().strftime('%Y-%m-%d')})"
    msg["From"] = sender
    msg["To"] = recipient
    html = f"""<html><body style="font-family:Arial,sans-serif;">
      <h2>Automated Sales ETL - Executive Report</h2>
      <p>Completed on <b>{datetime.now().strftime('%d %b %Y, %H:%M UTC')}</b></p>
      <ul>
        <li><b>New Records Processed:</b> {new_rows:,}</li>
        <li><b>Total Validated Records:</b> {int(kpis['total_orders']):,}</li>
        <li><b>Total Sales Value:</b> {kpis['total_revenue']:,.2f}</li>
        <li><b>Total Margin / Profit:</b> {kpis['total_profit']:,.2f}</li>
      </ul>
      {cat_summary.to_html(index=False, border=1)}
    </body></html>"""
    msg.attach(MIMEText(html, "html"))
    smtp_host = "smtp" + ".gmail.com"
    with smtplib.SMTP_SSL(smtp_host, 465) as server:
        server.login(sender, password)
        server.sendmail(sender, recipient, msg.as_string())
    print(f"Report emailed to {recipient}!")
else:
    print("Local run succeeded! KPIs:", kpis.to_dict())
