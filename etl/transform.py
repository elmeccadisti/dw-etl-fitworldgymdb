
"""
TRANSFORM STAGE

Database : staging_db
Source   : staging_db.oltp
Target   : staging_db.dw

Transformation is performed entirely inside staging_db.
"""

import time
from datetime import date, timedelta
from etl.db import get_connection


# =====================================================
# 1. SPECIAL EVENTS DATA (PDF PAGE 5)
# =====================================================

EVENT_DATA = [
    {
        "customer_id": "CC1",
        "customer_name": "Sears, Chicago 60640",
        "event_code": "L-A",
        "event_name": "All Day Rental",
        "event_date": date(2004, 1, 4),
        "amount": 3500
    },
    {
        "customer_id": "CC2",
        "customer_name": "Boeing, Chicago 60611",
        "event_code": "L-H",
        "event_name": "Half Day Rental",
        "event_date": date(2004, 1, 5),
        "amount": 2200
    }
]


# =====================================================
# 2. CLEAR STAGING DW TABLES
# =====================================================

def clear_dw_tables(conn):

    print("\nClearing staging DW tables...")

    with conn.cursor() as cur:
        cur.execute("""
            TRUNCATE TABLE
                dw.fact_event_sales,
                dw.fact_merchandise_sales,
                dw.fact_guest_pass_sales,
                dw.fact_membership_sales,
                dw.dim_event_type,
                dw.dim_corporate_customer,
                dw.dim_merchandise,
                dw.dim_pass_category,
                dw.dim_membership,
                dw.dim_member,
                dw.dim_date
            RESTART IDENTITY CASCADE
        """)

    print("Staging DW tables cleared.")


# =====================================================
# 3. HELPER FOR INSERT AND LOGGING
# =====================================================

def execute_transform(conn, table_name, query, params=None):

    start = time.perf_counter()

    with conn.cursor() as cur:
        if params is None:
            cur.execute(query)
        else:
            cur.execute(query, params)

        count = cur.rowcount

    duration = time.perf_counter() - start

    print(
        f"{table_name}: {count} rows transformed "
        f"in {duration:.3f} seconds"
    )

    return count


def execute_many_transform(conn, table_name, query, rows):

    start = time.perf_counter()

    with conn.cursor() as cur:
        cur.executemany(query, rows)
        count = cur.rowcount

    duration = time.perf_counter() - start

    print(
        f"{table_name}: {count} rows transformed "
        f"in {duration:.3f} seconds"
    )

    return count


# =====================================================
# 4. DIMENSION DATE
# =====================================================

def transform_dim_date(conn):

    print("\nTransforming dim_date...")

    with conn.cursor() as cur:

        cur.execute("""
            SELECT MIN(dt), MAX(dt)
            FROM (
                SELECT msdatepayed AS dt
                FROM oltp.member

                UNION ALL

                SELECT passdate
                FROM oltp.one_day_guest_pass

                UNION ALL

                SELECT saledate
                FROM oltp.sale_transaction
            ) AS dates
        """)

        min_date, max_date = cur.fetchone()

    event_dates = [
        event["event_date"] for event in EVENT_DATA
    ]

    min_date = min([min_date] + event_dates)
    max_date = max([max_date] + event_dates)

    # One-day safety margin
    current_date = min_date - timedelta(days=1)
    end_date = max_date + timedelta(days=1)

    rows = []

    while current_date <= end_date:

        rows.append((
            int(current_date.strftime("%Y%m%d")),
            current_date,
            current_date.day,
            current_date.month,
            current_date.strftime("%B"),
            (current_date.month - 1) // 3 + 1,
            current_date.year,
            current_date.strftime("%A"),
            current_date.weekday() >= 5
        ))

        current_date += timedelta(days=1)

    query = """
        INSERT INTO dw.dim_date (
            date_key,
            full_date,
            day,
            month,
            month_name,
            quarter,
            year,
            day_of_week,
            weekend_flag
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
    """

    execute_many_transform(
        conn,
        "dim_date",
        query,
        rows
    )


# =====================================================
# 5. OTHER DIMENSIONS
# =====================================================

def transform_dim_membership(conn):

    query = """
        INSERT INTO dw.dim_membership (
            mshpid,
            mshpname,
            mshpprice
        )
        SELECT
            mshpid,
            mshpname,
            mshpprice
        FROM oltp.membership
    """

    execute_transform(conn, "dim_membership", query)


def transform_dim_member(conn):

    query = """
        INSERT INTO dw.dim_member (
            membid,
            membname,
            membzip
        )
        SELECT
            membid,
            membname,
            membzip
        FROM oltp.member
    """

    execute_transform(conn, "dim_member", query)


def transform_dim_pass_category(conn):

    query = """
        INSERT INTO dw.dim_pass_category (
            passcatid,
            catname,
            price
        )
        SELECT
            passcatid,
            catname,
            price
        FROM oltp.one_day_pass_category
    """

    execute_transform(conn, "dim_pass_category", query)


def transform_dim_merchandise(conn):

    query = """
        INSERT INTO dw.dim_merchandise (
            mrchid,
            mrchname,
            mrchprice
        )
        SELECT
            mrchid,
            mrchname,
            mrchprice
        FROM oltp.merchandise
    """

    execute_transform(conn, "dim_merchandise", query)


def transform_dim_corporate_customer(conn):

    query = """
        INSERT INTO dw.dim_corporate_customer (
            corporate_customer_id,
            customer_name_location
        )
        VALUES (%s, %s)
    """

    rows = [
        (
            event["customer_id"],
            event["customer_name"]
        )
        for event in EVENT_DATA
    ]

    execute_many_transform(
        conn,
        "dim_corporate_customer",
        query,
        rows
    )


def transform_dim_event_type(conn):

    query = """
        INSERT INTO dw.dim_event_type (
            event_type_code,
            event_type_name
        )
        VALUES (%s, %s)
    """

    event_types = {}

    for event in EVENT_DATA:
        event_types[event["event_code"]] = event["event_name"]

    rows = list(event_types.items())

    execute_many_transform(
        conn,
        "dim_event_type",
        query,
        rows
    )


# =====================================================
# 6. FACT TABLES
# =====================================================

def transform_fact_membership_sales(conn):

    query = """
        INSERT INTO dw.fact_membership_sales (
            date_key,
            member_key,
            membership_key,
            membid,
            membership_amount
        )
        SELECT
            d.date_key,
            dm.member_key,
            ms.membership_key,
            m.membid,
            ms.mshpprice
        FROM oltp.member m
        JOIN dw.dim_date d
            ON d.full_date = m.msdatepayed
        JOIN dw.dim_member dm
            ON dm.membid = m.membid
        JOIN dw.dim_membership ms
            ON ms.mshpid = m.mshpid
        WHERE m.msdatepayed IS NOT NULL
    """

    execute_transform(
        conn,
        "fact_membership_sales",
        query
    )


def transform_fact_guest_pass_sales(conn):

    query = """
        INSERT INTO dw.fact_guest_pass_sales (
            date_key,
            member_key,
            pass_category_key,
            passid,
            pass_count,
            unit_price,
            sales_amount
        )
        SELECT
            d.date_key,
            dm.member_key,
            pc.pass_category_key,
            gp.passid,
            1,
            pc.price,
            pc.price
        FROM oltp.one_day_guest_pass gp
        JOIN dw.dim_date d
            ON d.full_date = gp.passdate
        JOIN dw.dim_member dm
            ON dm.membid = gp.membid
        JOIN dw.dim_pass_category pc
            ON pc.passcatid = gp.passcatid
    """

    execute_transform(
        conn,
        "fact_guest_pass_sales",
        query
    )


def transform_fact_merchandise_sales(conn):

    query = """
        INSERT INTO dw.fact_merchandise_sales (
            date_key,
            member_key,
            merchandise_key,
            strid,
            quantity,
            unit_price,
            sales_amount
        )
        SELECT
            d.date_key,
            dm.member_key,
            merch.merchandise_key,
            st.strid,
            sv.quantity,
            merch.mrchprice,
            sv.quantity * merch.mrchprice
        FROM oltp.sold_via sv
        JOIN oltp.sale_transaction st
            ON st.strid = sv.strid
        JOIN dw.dim_date d
            ON d.full_date = st.saledate
        JOIN dw.dim_member dm
            ON dm.membid = st.membid
        JOIN dw.dim_merchandise merch
            ON merch.mrchid = sv.mrchid
    """

    execute_transform(
        conn,
        "fact_merchandise_sales",
        query
    )


def transform_fact_event_sales(conn):

    query = """
        INSERT INTO dw.fact_event_sales (
            date_key,
            corporate_customer_key,
            event_type_key,
            amount_charged
        )
        SELECT
            d.date_key,
            cc.corporate_customer_key,
            et.event_type_key,
            %s
        FROM dw.dim_date d
        JOIN dw.dim_corporate_customer cc
            ON cc.corporate_customer_id = %s
        JOIN dw.dim_event_type et
            ON et.event_type_code = %s
        WHERE d.full_date = %s
    """

    rows = [
        (
            event["amount"],
            event["customer_id"],
            event["event_code"],
            event["event_date"]
        )
        for event in EVENT_DATA
    ]

    execute_many_transform(
        conn,
        "fact_event_sales",
        query,
        rows
    )


# =====================================================
# 7. VALIDATION
# =====================================================

def validate_transform(conn):

    print("\nValidating transformed data...")

    tables = [
        "dim_date",
        "dim_member",
        "dim_membership",
        "dim_pass_category",
        "dim_merchandise",
        "dim_corporate_customer",
        "dim_event_type",
        "fact_membership_sales",
        "fact_guest_pass_sales",
        "fact_merchandise_sales",
        "fact_event_sales"
    ]

    with conn.cursor() as cur:

        for table in tables:

            cur.execute(
                f"SELECT COUNT(*) FROM dw.{table}"
            )

            count = cur.fetchone()[0]

            print(f"{table}: {count} rows")


# =====================================================
# 8. MAIN TRANSFORMATION PROCESS
# =====================================================

def transform_data():

    conn = None

    try:

        conn = get_connection("staging_db")

        print("=" * 55)
        print("START TRANSFORMATION")
        print("=" * 55)

        # Clear previous transformation results
        clear_dw_tables(conn)

        # Date dimension
        transform_dim_date(conn)

        # Other dimensions
        print("\nTransforming other dimensions...")

        transform_dim_membership(conn)
        transform_dim_member(conn)
        transform_dim_pass_category(conn)
        transform_dim_merchandise(conn)
        transform_dim_corporate_customer(conn)
        transform_dim_event_type(conn)

        # Fact tables
        print("\nTransforming fact tables...")

        transform_fact_membership_sales(conn)
        transform_fact_guest_pass_sales(conn)
        transform_fact_merchandise_sales(conn)
        transform_fact_event_sales(conn)

        # Validate
        validate_transform(conn)

        # Commit transaction
        conn.commit()

        print("\n" + "=" * 55)
        print("TRANSFORMATION SUCCESS")
        print("=" * 55)

    except Exception as error:

        if conn:
            conn.rollback()

        print("\n" + "=" * 55)
        print("TRANSFORMATION FAILED")
        print("=" * 55)
        print("Error:", error)

        raise

    finally:

        if conn:
            conn.close()


# =====================================================
# 9. EXECUTION
# =====================================================

if __name__ == "__main__":
    transform_data()
