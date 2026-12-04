
"""
LOAD stage
Source : staging_db.dw
Target : dw_db.public

Strategy:
    Full reload
    1. Read all data from staging.
    2. Truncate target DW tables.
    3. Load dimensions first.
    4. Load fact table.
    5. Preserve surrogate keys.
    6. Reset identity sequences.
    7. Validate row counts.
    8. Commit as one transaction.
"""

import time
import psycopg2
from psycopg2 import sql

from etl.db import get_connection


# =====================================================
# 1. LOAD CONFIGURATION
# =====================================================

LOAD_CONFIG = [
    (
        "dim_calendar",
        [
            "calendar_key",
            "full_date",
            "day",
            "month",
            "quarter",
            "year"
        ],
        None
    ),
    (
        "dim_customer",
        [
            "cust_key",
            "cust_id",
            "custname",
            "ccategory",
            "zip"
        ],
        "cust_key"
    ),
    (
        "dim_item",
        [
            "item_key",
            "item_id",
            "category",
            "type"
        ],
        "item_key"
    ),
    (
        "fact_revenue",
        [
            "revenue_key",
            "calendar_key",
            "cust_key",
            "item_key",
            "amount",
            "quant"
        ],
        "revenue_key"
    )
]


# =====================================================
# 2. READ DATA FROM STAGING
# =====================================================

def extract_staging_data(conn):
    print("\nReading data from staging_db.dw...")

    data = {}

    with conn.cursor() as cur:
        for table, columns, identity_column in LOAD_CONFIG:

            query = sql.SQL(
                "SELECT {} FROM dw.{}"
            ).format(
                sql.SQL(", ").join(
                    sql.Identifier(column)
                    for column in columns
                ),
                sql.Identifier(table)
            )

            cur.execute(query)
            data[table] = cur.fetchall()

            print(
                f"{table}: {len(data[table])} rows retrieved"
            )

    return data


# =====================================================
# 3. CLEAR TARGET DW TABLES
# =====================================================

def clear_target_tables(conn):
    print("\nClearing target DW tables...")

    table_names = [
        sql.Identifier("public", table)
        for table, columns, identity_column in LOAD_CONFIG
    ]

    query = sql.SQL(
        "TRUNCATE TABLE {} RESTART IDENTITY CASCADE"
    ).format(
        sql.SQL(", ").join(table_names)
    )

    with conn.cursor() as cur:
        cur.execute(query)

    print("Target DW tables cleared.")


# =====================================================
# 4. LOAD DATA INTO TARGET DW
# =====================================================

def load_table(conn, table, columns, rows):
    start_time = time.perf_counter()

    if not rows:
        print(f"{table}: 0 rows loaded")
        return 0

    query = sql.SQL(
        "INSERT INTO public.{} ({}) VALUES ({})"
    ).format(
        sql.Identifier(table),
        sql.SQL(", ").join(
            sql.Identifier(column)
            for column in columns
        ),
        sql.SQL(", ").join(
            sql.Placeholder() for column in columns
        )
    )

    with conn.cursor() as cur:
        cur.executemany(query, rows)
        total_rows = cur.rowcount

    duration = time.perf_counter() - start_time

    print(
        f"{table}: {total_rows} rows loaded "
        f"in {duration:.3f} seconds"
    )

    return total_rows


# =====================================================
# 5. RESET IDENTITY SEQUENCES
# =====================================================

def reset_identity_sequences(conn):
    print("\nResetting identity sequences...")

    with conn.cursor() as cur:

        for table, columns, identity_column in LOAD_CONFIG:

            if identity_column is None:
                continue

            cur.execute(
                sql.SQL(
                    "SELECT MAX({}), COUNT(*) "
                    "FROM public.{}"
                ).format(
                    sql.Identifier(identity_column),
                    sql.Identifier(table)
                )
            )

            max_value, total_rows = cur.fetchone()

            cur.execute(
                """
                SELECT setval(
                    pg_get_serial_sequence(%s, %s),
                    %s,
                    %s
                )
                """,
                (
                    f"public.{table}",
                    identity_column,
                    max_value if max_value is not None else 1,
                    total_rows > 0
                )
            )

    print("Identity sequences reset successfully.")


# =====================================================
# 6. VALIDATE LOADED DATA
# =====================================================

def validate_loaded_data(conn, expected_data):
    print("\nValidating loaded data...")

    with conn.cursor() as cur:

        for table, columns, identity_column in LOAD_CONFIG:

            cur.execute(
                sql.SQL(
                    "SELECT COUNT(*) FROM public.{}"
                ).format(
                    sql.Identifier(table)
                )
            )

            actual_rows = cur.fetchone()[0]
            expected_rows = len(expected_data[table])

            if actual_rows != expected_rows:
                raise ValueError(
                    f"Row count mismatch in {table}: "
                    f"expected {expected_rows}, "
                    f"got {actual_rows}"
                )

            print(
                f"{table}: {actual_rows} rows - PASS"
            )


# =====================================================
# 7. MAIN LOAD PROCESS
# =====================================================

def load_data():

    start_time = time.perf_counter()

    print("\n" + "=" * 55)
    print("START LOADING")
    print("=" * 55)

    staging_conn = None
    dw_conn = None

    try:
        # Connect to staging database
        staging_conn = get_connection("staging_db")

        # Read staging data
        staging_data = extract_staging_data(staging_conn)

        # Connect to final DW database
        dw_conn = get_connection("dw_db")
        dw_conn.autocommit = False

        try:
            # Clear target tables
            clear_target_tables(dw_conn)

            # Load dimensions and fact
            print("\nLoading dimensions and fact table...")

            for table, columns, identity_column in LOAD_CONFIG:

                load_table(
                    dw_conn,
                    table,
                    columns,
                    staging_data[table]
                )

            # Reset identity sequences
            reset_identity_sequences(dw_conn)

            # Validate row counts
            validate_loaded_data(dw_conn, staging_data)

            # Commit transaction
            dw_conn.commit()

        except Exception:
            dw_conn.rollback()
            raise

        duration = time.perf_counter() - start_time

        print("\n" + "=" * 55)
        print("LOADING SUCCESS")
        print(f"Total duration: {duration:.3f} seconds")
        print("=" * 55)

    except Exception as error:
        print("\n" + "=" * 55)
        print("LOADING FAILED")
        print(f"Error: {error}")
        print("=" * 55)

        raise

    finally:
        if staging_conn is not None:
            staging_conn.close()

        if dw_conn is not None:
            dw_conn.close()


# =====================================================
# 8. RUN PROGRAM
# =====================================================

if __name__ == "__main__":
    load_data()
