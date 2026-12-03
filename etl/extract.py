
"""
EXTRACT STAGE
Source  : oltp_db.public
Target  : staging_db.oltp

Method  : PostgreSQL COPY
Purpose : Copy OLTP data into staging without transformation.
"""

import time
import tempfile
import psycopg2
from psycopg2 import sql

from etl.db import get_connection


# =====================================================
# 1. TABLE CONFIGURATION
# =====================================================

TABLES = {
    "membership": [
        "mshpid",
        "mshpname",
        "mshpprice"
    ],

    "one_day_pass_category": [
        "passcatid",
        "catname",
        "price"
    ],

    "merchandise": [
        "mrchid",
        "mrchname",
        "mrchprice"
    ],

    "member": [
        "membid",
        "membname",
        "membzip",
        "mshpid",
        "msdatepayed"
    ],

    "sale_transaction": [
        "strid",
        "saledate",
        "membid"
    ],

    "one_day_guest_pass": [
        "passid",
        "passdate",
        "passcatid",
        "membid"
    ],

    "sold_via": [
        "strid",
        "mrchid",
        "quantity"
    ]
}


# =====================================================
# 2. COPY DATA BETWEEN DATABASES
# =====================================================


def copy_table(src_conn, dst_conn, table, columns):

    cols = sql.SQL(", ").join(
        sql.Identifier(col) for col in columns
    )

    # Query untuk membaca data dari OLTP
    copy_out = sql.SQL("""
        COPY (
            SELECT {cols}
            FROM public.{table}
        )
        TO STDOUT WITH (FORMAT CSV)
    """).format(
        cols=cols,
        table=sql.Identifier(table)
    )

    # Query untuk memasukkan data ke staging
    copy_in = sql.SQL("""
        COPY oltp.{table} ({cols})
        FROM STDIN WITH (FORMAT CSV)
    """).format(
        table=sql.Identifier(table),
        cols=cols
    )

    # Gunakan temporary file dalam mode binary
    with tempfile.SpooledTemporaryFile(
        max_size=100 * 1024 * 1024,
        mode="w+b"
    ) as buffer:

        # Extract dari OLTP
        with src_conn.cursor() as src_cur:
            src_cur.copy_expert(copy_out, buffer)

        # Kembali ke awal file
        buffer.seek(0)

        # Load ke staging
        with dst_conn.cursor() as dst_cur:
            dst_cur.copy_expert(copy_in, buffer)

    return True



# =====================================================
# 3. GET ROW COUNT
# =====================================================

def get_row_count(conn, schema, table):

    query = sql.SQL("""
        SELECT COUNT(*)
        FROM {}.{}
    """).format(
        sql.Identifier(schema),
        sql.Identifier(table)
    )

    with conn.cursor() as cur:
        cur.execute(query)
        return cur.fetchone()[0]


# =====================================================
# 4. MAIN EXTRACTION PROCESS
# =====================================================

def extract_data():

    src_conn = None
    dst_conn = None

    try:

        # Connect to source and staging databases
        src_conn = get_connection("oltp_db")
        dst_conn = get_connection("staging_db")

        print("=" * 55)
        print("START EXTRACTION")
        print("=" * 55)

        # Clear staging tables before extraction
        with dst_conn.cursor() as cur:

            tables_to_truncate = sql.SQL(", ").join(
                sql.Identifier("oltp", table)
                for table in TABLES
            )

            cur.execute(
                sql.SQL("TRUNCATE TABLE {}").format(
                    tables_to_truncate
                )
            )

        print("Staging tables truncated successfully.")

        total_extracted = 0
        total_loaded = 0

        # Process each table
        for table, columns in TABLES.items():

            print(f"\nProcessing table: {table}")

            start_time = time.perf_counter()

            # Count source rows
            source_count = get_row_count(
                src_conn,
                "public",
                table
            )

            # Copy data
            copy_table(
                src_conn,
                dst_conn,
                table,
                columns
            )

            # Count staging rows
            staging_count = get_row_count(
                dst_conn,
                "oltp",
                table
            )

            duration = time.perf_counter() - start_time

            # Validate row counts
            if source_count != staging_count:

                raise Exception(
                    f"Row count mismatch in {table}: "
                    f"source={source_count}, "
                    f"staging={staging_count}"
                )

            total_extracted += source_count
            total_loaded += staging_count

            # Display extraction log
            print(f"Source rows : {source_count}")
            print(f"Loaded rows : {staging_count}")
            print(f"Duration    : {duration:.3f} seconds")
            print("Status      : SUCCESS")

        # Commit all extraction operations
        dst_conn.commit()

        print("\n" + "=" * 55)
        print("EXTRACTION SUCCESS")
        print("=" * 55)
        print(f"Total extracted : {total_extracted}")
        print(f"Total loaded    : {total_loaded}")
        print("All row counts match.")

    except Exception as error:

        if dst_conn:
            dst_conn.rollback()

        print("\n" + "=" * 55)
        print("EXTRACTION FAILED")
        print("=" * 55)
        print("Error:", error)

        raise

    finally:

        if src_conn:
            src_conn.close()

        if dst_conn:
            dst_conn.close()


# =====================================================
# 5. EXECUTION
# =====================================================

if __name__ == "__main__":
    extract_data()
