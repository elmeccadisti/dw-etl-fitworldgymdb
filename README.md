# FIT-WORLD GYM Data Warehouse – ETL Pipeline

## 1. Project Overview

Project ini merupakan implementasi Data Warehouse untuk FIT-WORLD GYM menggunakan proses Extract, Transform, Load (ETL).

Tujuan project adalah mengintegrasikan data operasional gym dan data special events ke dalam Data Warehouse sehingga informasi revenue dapat dianalisis secara terstruktur.

Pipeline ETL dibangun menggunakan Python dan PostgreSQL dengan tahapan Extract, Transform, Load, dan Validate.

## 2. Database Architecture

Project menggunakan tiga database PostgreSQL:

| Database | Schema | Fungsi |
|---|---|---|
| `oltp_db` | `public` | Menyimpan data operasional sumber |
| `staging_db` | `oltp` | Menyimpan salinan data OLTP |
| `staging_db` | `dw` | Menyimpan hasil transformasi |
| `dw_db` | `public` | Menyimpan Data Warehouse akhir |

Alur ETL:

```text
OLTP DB
   |
   | Extract
   v
STAGING DB (oltp)
   |
   | Transform
   v
STAGING DB (dw)
   |
   | Load
   v
DW DB
   |
   | Validate
   v
Final Data Warehouse
```

## 3. Data Warehouse Schema

Data Warehouse menggunakan pendekatan **Star Schema** yang terdiri dari tiga dimension tables dan satu fact table.

### Dimension Tables

1. `dim_calendar`: Menyimpan informasi tanggal, hari, bulan, kuartal, dan tahun.
2. `dim_customer`: Menyimpan informasi pelanggan, termasuk ID, nama, kategori pelanggan, dan ZIP.
3. `dim_item`: Menyimpan informasi item, kategori, dan jenis item.

### Fact Table

`fact_revenue`: Menyimpan transaksi revenue dengan atribut:
- `calendar_key`
- `cust_key`
- `item_key`
- `amount`
- `quant`

Fact table mengintegrasikan revenue dari membership, guest pass, merchandise, dan special events.

## 4. Project Structure

```text
dw-etl-fitworldgymdb/
│
├── config/
│   └── .env
│
├── sql/
│   ├── 00_create_databases.sql
│   ├── 01_oltp_schema.sql
│   ├── 02_oltp_data.sql
│   ├── 03_staging_oltp_schema.sql
│   ├── 04_staging_dw_schema.sql
│   └── 05_dw_schema.sql
│
├── etl/
│   ├── __init__.py
│   ├── db.py
│   ├── extract.py
│   ├── transform.py
│   ├── load.py
│   └── validate.py
│
├── logs/
│   └── etl_run.txt
│
├── main.py
└── README.md
```

## 5. Technologies Used

- **PostgreSQL** – Database Management System.
- **Python** – Programming language for ETL implementation.
- **psycopg2** – Python library for PostgreSQL connection.
- **python-dotenv** – Managing database connection configuration.
- **Visual Studio Code** – Development environment.

## 6. Installation and Configuration

### Install Dependencies

```bash
pip install psycopg2-binary python-dotenv
```

### Database Configuration

Create a `.env` file inside the `config` folder with the following variables:

```env
DB_HOST=localhost
DB_PORT=5432
DB_USER=your_postgres_username
DB_PASSWORD=your_postgres_password
```

Replace the values with your PostgreSQL connection credentials.

**Important:** Do not share or commit the `.env` file because it contains database credentials.

## 7. How to Run the Pipeline

Make sure the three databases have been created and the required SQL scripts have been executed.

Open the terminal in the project directory and run:

```bash
python main.py
```

The pipeline will execute the following stages automatically:

1. **Extract:** Copies source data from `oltp_db` into the `oltp` schema in `staging_db`.
2. **Transform:** Processes the source data and populates the dimension and fact tables in the `dw` schema in `staging_db`.
3. **Load:** Transfers the transformed data into the final Data Warehouse in `dw_db`.
4. **Validate:** Checks row counts, fact grain, revenue totals, referential integrity, duplicate business keys, and NULL values.

## 8. Validation Results

The final Data Warehouse is expected to contain:

| Table | Expected Rows |
|---|---:|
| `dim_calendar` | 7 |
| `dim_customer` | 5 |
| `dim_item` | 11 |
| `fact_revenue` | 12 |
| **Total** | **35** |

### Revenue Validation

| Revenue Source | Expected Revenue |
|---|---:|
| Membership | $1,600.00 |
| Guest Pass | $43.00 |
| Merchandise | $65.00 |
| Special Event | $5,700.00 |
| **Total Revenue** | **$7,408.00** |

Validation is considered successful when all validation checks return `PASS`.

## 9. Load Strategy

This project implements a **Full Reload** strategy.

The staging Data Warehouse tables are cleared and rebuilt during transformation. The final Data Warehouse is then reloaded from staging, preserving the generated surrogate keys.

This approach allows the pipeline to be executed repeatedly without accumulating duplicate records.

## 10. Project Output

The final output is a Data Warehouse containing integrated revenue information from FIT-WORLD GYM's operational transactions and special events.

The pipeline execution log is stored in:

```text
logs/etl_run.txt
```

This file contains the execution output and can be used as evidence of the ETL process.