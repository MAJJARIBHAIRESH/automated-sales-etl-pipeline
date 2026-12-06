# 🏭 Automated Sales ETL Pipeline & Star-Schema Data Warehouse

![Python](https://shields.io)
![SQL & MySQL](https://shields.io)
![GitHub Actions](https://shields.io)
![Data Quality](https://shields.io)

## 📌 Overview

**Automated Sales ETL Pipeline** is an end-to-end data engineering solution that extracts Superstore retail transactions (`9,994` raw records), performs automated cleaning, deduplication, and referential integrity validation in **Pandas**, loads the data incrementally into a **Star-Schema Data Warehouse** (`dim_customer`, `dim_product`, `dim_date`, `fact_sales`), and dispatches **automated weekly HTML KPI reports** via **GitHub Actions** and Gmail SMTP.

---

## 🎬 End-to-End ETL & Automated Reporting Workflow

![Automated Sales ETL Pipeline Workflow](etl_workflow.gif)

---

## 🏗️ Star-Schema Warehouse Architecture

![Automated Sales ETL Architecture](docs/architecture.png)

### Dimensional Data Model
* **`dim_customer`**: Customer ID, name, segment, region, state, and city attributes.
* **`dim_product`**: Product ID, product name, category, and sub-category hierarchy.
* **`dim_date`**: Order date keys with extracted calendar year, quarter, and month attributes.
* **`fact_sales`**: Central transaction table storing `order_id`, foreign dimension keys, `sales`, `quantity`, `discount`, and `profit`.

---

## 📊 Pipeline Validation & Execution Benchmarks

| Pipeline Metric | Result | Verification Details |
| :--- | :---: | :--- |
| 📥 **Raw Staging Records** | **9,994** | Extracted from `data/sales.csv` with Latin-1 encoding handling |
| 🧹 **Validated Unique Records** | **9,986** | Deduplicated on `(Order ID, Product ID)` composite key |
| 🔗 **Unmatched Dimension Keys** | **0** | 100% referential integrity verified before fact load |
| 🔁 **Repeat-Run Duplicates** | **0** | Idempotent incremental loading (`INSERT OR IGNORE`) |
| 📧 **Automated Scheduling** | **Weekly + On-Push** | GitHub Actions (`cron: '0 3 * * 1'`) emails executive HTML KPIs |

---

## 🗂️ Repository Structure

* `etl.py` & `load_to_mysql.py` — Core Python ETL extraction, transformation & MySQL Star-Schema loader
* `validate_data.py` & `test_connection.py` — Pre-load referential integrity checks and DB connection tests
* `weekly_etl_report.py` — Automated cloud ETL runner & HTML executive email reporter
* `.github/workflows/weekly_etl.yml` — Scheduled Monday cron & `data/sales.csv` push-triggered workflow
* `docs/architecture.png` — System architecture diagram

---

## 🚀 Quickstart

```bash
# 1. Clone repository & install dependencies
git clone https://github.com
cd automated-sales-etl-pipeline
pip install -r requirements.txt

# 2. Run MySQL Star-Schema ETL pipeline
python load_to_mysql.py

# 3. Run automated validation & email KPI report
python weekly_etl_report.py
```
