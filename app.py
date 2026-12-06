"""Interactive Star-Schema ETL Pipeline & SQL Data Warehouse Explorer."""
import sqlite3
import time
from pathlib import Path
import pandas as pd
import plotly.express as px
import streamlit as st

st.set_page_config(page_title="Automated Sales ETL Warehouse", page_icon="🏭", layout="wide")

st.markdown("""
<style>
.hero {
    background: linear-gradient(135deg, #0F172A 0%, #065F46 55%, #0D9488 100%);
    padding: 1.5rem 2rem;
    border-radius: 16px;
    color: white;
    margin-bottom: 1.2rem;
}
.hero h1 { margin: 0; font-size: 1.9rem; }
.hero p { margin: 0.35rem 0 0 0; opacity: 0.92; }
</style>
<div class="hero">
  <h1>🏭 Automated Sales ETL Pipeline & Star-Schema Warehouse</h1>
  <p>Extract · Clean · Validate · Incremental Star-Schema Load & Automated Weekly Email Reporting</p>
</div>
""", unsafe_allow_html=True)

DB_PATH = Path("warehouse_demo.db")

def run_etl_pipeline(incremental=True):
    t0 = time.perf_counter()
    src_file = "data/sales.csv" if Path("data/sales.csv").exists() else "data/cleaned_sales.csv"
    df = pd.read_csv(src_file, encoding="latin1")
    df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    if not incremental:
        cur.executescript("DROP TABLE IF EXISTS fact_sales; DROP TABLE IF EXISTS dim_customer; DROP TABLE IF EXISTS dim_product; DROP TABLE IF EXISTS dim_date;")

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS dim_customer (customer_id TEXT PRIMARY KEY, customer_name TEXT, segment TEXT, region TEXT, state TEXT, city TEXT);
        CREATE TABLE IF NOT EXISTS dim_product (product_id TEXT PRIMARY KEY, product_name TEXT, category TEXT, sub_category TEXT);
        CREATE TABLE IF NOT EXISTS dim_date (order_date TEXT PRIMARY KEY, year INTEGER, month INTEGER);
        CREATE TABLE IF NOT EXISTS fact_sales (row_id INTEGER PRIMARY KEY, order_id TEXT, order_date TEXT, customer_id TEXT, product_id TEXT, sales REAL, quantity INTEGER, discount REAL, profit REAL);
    """)

    before_count = cur.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]

    cust_cols = [c for c in ["customer_id", "customer_name", "segment", "region", "state", "city"] if c in df.columns]
    df[cust_cols].drop_duplicates("customer_id").to_sql("dim_customer_tmp", conn, if_exists="replace", index=False)
    cur.execute(f"INSERT OR IGNORE INTO dim_customer ({','.join(cust_cols)}) SELECT {','.join(cust_cols)} FROM dim_customer_tmp")

    prod_cols = [c for c in ["product_id", "product_name", "category", "sub_category"] if c in df.columns]
    df[prod_cols].drop_duplicates("product_id").to_sql("dim_product_tmp", conn, if_exists="replace", index=False)
    cur.execute(f"INSERT OR IGNORE INTO dim_product ({','.join(prod_cols)}) SELECT {','.join(prod_cols)} FROM dim_product_tmp")

    dt = pd.to_datetime(df["order_date"], errors="coerce")
    dim_dt = pd.DataFrame({"order_date": df["order_date"], "year": dt.dt.year, "month": dt.dt.month}).drop_duplicates("order_date")
    dim_dt.to_sql("dim_date_tmp", conn, if_exists="replace", index=False)
    cur.execute("INSERT OR IGNORE INTO dim_date SELECT order_date, year, month FROM dim_date_tmp")

    fact_cols = [c for c in ["row_id", "order_id", "order_date", "customer_id", "product_id", "sales", "quantity", "discount", "profit"] if c in df.columns]
    df[fact_cols].drop_duplicates("row_id").to_sql("fact_tmp", conn, if_exists="replace", index=False)
    cur.execute(f"INSERT OR IGNORE INTO fact_sales ({','.join(fact_cols)}) SELECT {','.join(fact_cols)} FROM fact_tmp")

    cur.executescript("DROP TABLE IF EXISTS dim_customer_tmp; DROP TABLE IF EXISTS dim_product_tmp; DROP TABLE IF EXISTS dim_date_tmp; DROP TABLE IF EXISTS fact_tmp;")
    conn.commit()

    after_count = cur.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0]
    unmatched = cur.execute("SELECT COUNT(*) FROM fact_sales f LEFT JOIN dim_customer c ON f.customer_id = c.customer_id LEFT JOIN dim_product p ON f.product_id = p.product_id WHERE c.customer_id IS NULL OR p.product_id IS NULL").fetchone()[0]
    conn.close()

    return {"staging": len(df), "inserted": after_count - before_count, "total_fact": after_count, "unmatched": unmatched, "elapsed": round(time.perf_counter() - t0, 3)}

if not DB_PATH.exists():
    st.session_state["last_run"] = run_etl_pipeline(incremental=False)

with st.sidebar:
    st.header("⚙️ ETL Pipeline Controls")
    if st.button("▶️ Run Incremental ETL Load", type="primary", use_container_width=True):
        st.session_state["last_run"] = run_etl_pipeline(incremental=True)
    if st.button("🔄 Full Warehouse Rebuild", use_container_width=True):
        st.session_state["last_run"] = run_etl_pipeline(incremental=False)
    st.info("Weekly GitHub Actions scheduler cleans data/sales.csv and emails an HTML KPI report every Monday.")

stats = st.session_state.get("last_run", {"staging": 9994, "inserted": 0, "total_fact": 9994, "unmatched": 0, "elapsed": 0.4})
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Staging Records", f"{stats['staging']:,}")
c2.metric("New Rows Inserted", f"{stats['inserted']:,}")
c3.metric("Total Fact Records", f"{stats['total_fact']:,}")
c4.metric("Unmatched Dimensions", stats["unmatched"])
c5.metric("Execution Time", f"{stats['elapsed']}s")

tab1, tab2, tab3 = st.tabs(["📊 Warehouse Analytics", "🗄️ Live SQL Query Runner", "🏗️ Star-Schema Architecture"])
conn = sqlite3.connect(DB_PATH)
with tab1:
    df_cat = pd.read_sql("SELECT p.category, c.region, ROUND(SUM(f.sales), 2) AS total_sales, ROUND(SUM(f.profit), 2) AS total_profit FROM fact_sales f JOIN dim_product p ON f.product_id = p.product_id JOIN dim_customer c ON f.customer_id = c.customer_id GROUP BY p.category, c.region", conn)
    col_a, col_b = st.columns(2)
    col_a.plotly_chart(px.bar(df_cat, x="category", y="total_sales", color="region", barmode="group", title="Revenue by Category & Region"), use_container_width=True)
    col_b.plotly_chart(px.bar(df_cat, x="category", y="total_profit", color="region", barmode="group", title="Profit by Category & Region"), use_container_width=True)

with tab2:
    default_sql = "SELECT p.category, p.sub_category, COUNT(*) AS orders, ROUND(SUM(f.sales), 2) AS revenue, ROUND(SUM(f.profit), 2) AS profit FROM fact_sales f JOIN dim_product p ON f.product_id = p.product_id GROUP BY p.category, p.sub_category ORDER BY revenue DESC LIMIT 10;"
    sql_input = st.text_area("Execute SQL against Star-Schema Warehouse:", value=default_sql, height=130)
    if st.button("Run SQL Query"):
        try:
            st.dataframe(pd.read_sql(sql_input, conn), use_container_width=True)
        except Exception as e:
            st.error(f"SQL Error: {e}")

with tab3:
    if Path("docs/architecture.png").exists():
        st.image("docs/architecture.png", caption="End-to-End Automated Sales ETL Architecture", use_container_width=True)
conn.close()
