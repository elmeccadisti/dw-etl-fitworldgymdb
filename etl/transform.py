
"""
TRANSFORM STAGE

Database : staging_db
Source   : staging_db.oltp
Target   : staging_db.dw

Final star schema:
- dim_calendar
- dim_customer
- dim_item
- fact_revenue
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
        "customer_name": "Sears",
        "zip": "60640",
        "item_id": "EVENT-L-A",
        "item_category": "Special Event",
        "item_type": "All Day Rental",
        "event_date": date(2004, 1, 4),
        "amount": 3500,
        "quantity": 1
    },
    {
        "customer_id": "CC2",
        "customer_name": "Boeing",
        "zip": "60611",
        "item_id": "EVENT-L-H",
        "item_category": "Special Event",
        "item_type": "Half Day Rental",
        "event_date": date(2004, 1, 5),
        "amount": 2200,
        "quantity": 1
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
                dw.fact_revenue,
                dw.dim_item,
                dw.dim_customer,
                dw.dim_calendar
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
# 4. DIMENSION CALENDAR
# =====================================================

def transform_dim_calendar(conn):

    print("\nTransforming dim_calendar...")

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
            WHERE dt IS NOT NULL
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
            (current_date.month - 1) // 3 + 1,
            current_date.year
        ))

        current_date += timedelta(days=1)

    query = """
        INSERT INTO dw.dim_calendar (
            calendar_key,
            full_date,
            day,
            month,
            quarter,
            year
        )
        VALUES (%s, %s, %s, %s, %s, %s)
    """

    execute_many_transform(
        conn,
        "dim_calendar",
        query,
        rows
    )


# =====================================================
# 5. DIMENSION CUSTOMER
# =====================================================

def transform_dim_customer(conn):

    print("\nTransforming dim_customer...")

    # Individual customers from OLTP member
    query_member = """
        INSERT INTO dw.dim_customer (
            cust_id,
            custname,
            ccategory,
            zip
        )
        SELECT
            'MEMBER-' || membid::TEXT,
            membname,
            'Ind',
            COALESCE(membzip::TEXT, 'Unknown')
        FROM oltp.member
        ON CONFLICT (cust_id) DO NOTHING
    """

    execute_transform(
        conn,
        "dim_customer (individual)",
        query_member
    )

    # Corporate customers from special events
    query_corporate = """
        INSERT INTO dw.dim_customer (
            cust_id,
            custname,
            ccategory,
            zip
        )
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (cust_id) DO NOTHING
    """

    rows = [
        (
            "CORP-" + event["customer_id"],
            event["customer_name"],
            "Corp",
            event["zip"]
        )
        for event in EVENT_DATA
    ]

    execute_many_transform(
        conn,
        "dim_customer (corporate)",
        query_corporate,
        rows
    )


# =====================================================
# 6. DIMENSION ITEM
# =====================================================

def transform_dim_item(conn):

    print("\nTransforming dim_item...")

    # Membership items
    query_membership = """
        INSERT INTO dw.dim_item (
            item_id,
            category,
            type
        )
        SELECT
            'MEM-' || mshpid,
            'Membership',
            mshpname
        FROM oltp.membership
        ON CONFLICT (item_id) DO NOTHING
    """

    execute_transform(
        conn,
        "dim_item (membership)",
        query_membership
    )

    # One-day pass items
    query_pass = """
        INSERT INTO dw.dim_item (
            item_id,
            category,
            type
        )
        SELECT
            'PASS-' || passcatid,
            'One Day Pass',
            catname
        FROM oltp.one_day_pass_category
        ON CONFLICT (item_id) DO NOTHING
    """

    execute_transform(
        conn,
        "dim_item (one day pass)",
        query_pass
    )

    # Merchandise items
    query_merchandise = """
        INSERT INTO dw.dim_item (
            item_id,
            category,
            type
        )
        SELECT
            'MERCH-' || mrchid,
            'Merchandise',
            mrchname
        FROM oltp.merchandise
        ON CONFLICT (item_id) DO NOTHING
    """

    execute_transform(
        conn,
        "dim_item (merchandise)",
        query_merchandise
    )

    # Special event items
    query_event = """
        INSERT INTO dw.dim_item (
            item_id,
            category,
            type
        )
        VALUES (%s, %s, %s)
        ON CONFLICT (item_id) DO NOTHING
    """

    event_types = {}

    for event in EVENT_DATA:
        event_types[event["item_id"]] = (
            event["item_category"],
            event["item_type"]
        )

    rows = [
        (item_id, category, item_type)
        for item_id, (category, item_type)
        in event_types.items()
    ]

    execute_many_transform(
        conn,
        "dim_item (special event)",
        query_event,
        rows
    )


# =====================================================
# 7. FACT REVENUE
# =====================================================

def transform_fact_revenue(conn):

    print("\nTransforming fact_revenue...")

    # -------------------------------------------------
    # A. Membership revenue
    # Grain: one row per membership payment
    # -------------------------------------------------

    query_membership = """
        INSERT INTO dw.fact_revenue (
            calendar_key,
            cust_key,
            item_key,
            amount,
            quant
        )
        SELECT
            d.calendar_key,
            c.cust_key,
            i.item_key,
            mp.mshpprice,
            1
        FROM oltp.member m
        JOIN oltp.membership mp
            ON m.mshpid = mp.mshpid
        JOIN dw.dim_calendar d
            ON d.full_date = m.msdatepayed
        JOIN dw.dim_customer c
            ON c.cust_id = 'MEMBER-' || m.membid::TEXT
        JOIN dw.dim_item i
            ON i.item_id = 'MEM-' || m.mshpid
        WHERE m.msdatepayed IS NOT NULL
    """

    execute_transform(
        conn,
        "fact_revenue (membership)",
        query_membership
    )

    # -------------------------------------------------
    # B. Guest pass revenue
    # Grain: one row per guest pass
    # -------------------------------------------------

    query_guest_pass = """
        INSERT INTO dw.fact_revenue (
            calendar_key,
            cust_key,
            item_key,
            amount,
            quant
        )
        SELECT
            d.calendar_key,
            c.cust_key,
            i.item_key,
            pc.price,
            1
        FROM oltp.one_day_guest_pass gp
        JOIN dw.dim_calendar d
            ON d.full_date = gp.passdate
        JOIN dw.dim_customer c
            ON c.cust_id = 'MEMBER-' || gp.membid::TEXT
        JOIN dw.dim_item i
            ON i.item_id = 'PASS-' || gp.passcatid
        JOIN oltp.one_day_pass_category pc
            ON pc.passcatid = gp.passcatid
    """

    execute_transform(
        conn,
        "fact_revenue (guest pass)",
        query_guest_pass
    )

    # -------------------------------------------------
    # C. Merchandise revenue
    # Grain: one row per merchandise item per transaction
    # -------------------------------------------------

    query_merchandise = """
        INSERT INTO dw.fact_revenue (
            calendar_key,
            cust_key,
            item_key,
            amount,
            quant
        )
        SELECT
            d.calendar_key,
            c.cust_key,
            i.item_key,
            sv.quantity * merch.mrchprice,
            sv.quantity
        FROM oltp.sold_via sv
        JOIN oltp.sale_transaction st
            ON st.strid = sv.strid
        JOIN dw.dim_calendar d
            ON d.full_date = st.saledate
        JOIN dw.dim_customer c
            ON c.cust_id = 'MEMBER-' || st.membid::TEXT
        JOIN dw.dim_item i
            ON i.item_id = 'MERCH-' || sv.mrchid
        JOIN oltp.merchandise merch
            ON merch.mrchid = sv.mrchid
    """

    execute_transform(
        conn,
        "fact_revenue (merchandise)",
        query_merchandise
    )

    # -------------------------------------------------
    # D. Special event revenue
    # Grain: one row per special event rental
    # -------------------------------------------------

    query_event = """
        INSERT INTO dw.fact_revenue (
            calendar_key,
            cust_key,
            item_key,
            amount,
            quant
        )
        SELECT
            d.calendar_key,
            c.cust_key,
            i.item_key,
            %s,
            %s
        FROM dw.dim_calendar d
        JOIN dw.dim_customer c
            ON c.cust_id = %s
        JOIN dw.dim_item i
            ON i.item_id = %s
        WHERE d.full_date = %s
    """

    rows = [
        (
            event["amount"],
            event["quantity"],
            "CORP-" + event["customer_id"],
            event["item_id"],
            event["event_date"]
        )
        for event in EVENT_DATA
    ]

    execute_many_transform(
        conn,
        "fact_revenue (special event)",
        query_event,
        rows
    )


# =====================================================
# 8. VALIDATION
# =====================================================

def validate_transform(conn):

    print("\nValidating transformed data...")

    tables = [
        "dim_calendar",
        "dim_customer",
        "dim_item",
        "fact_revenue"
    ]

    with conn.cursor() as cur:

        for table in tables:

            cur.execute(
                f"SELECT COUNT(*) FROM dw.{table}"
            )

            count = cur.fetchone()[0]

            print(f"{table}: {count} rows")

        # Check NULL foreign keys
        cur.execute("""
            SELECT COUNT(*)
            FROM dw.fact_revenue
            WHERE calendar_key IS NULL
               OR cust_key IS NULL
               OR item_key IS NULL
        """)

        null_count = cur.fetchone()[0]

        if null_count > 0:
            raise ValueError(
                f"Found {null_count} fact rows with NULL foreign keys"
            )

        # Check revenue total
        cur.execute("""
            SELECT
                COUNT(*),
                SUM(amount),
                SUM(quant)
            FROM dw.fact_revenue
        """)

        fact_count, total_revenue, total_quantity = cur.fetchone()

        print("\nRevenue summary:")
        print(f"Fact rows       : {fact_count}")
        print(f"Total revenue   : {total_revenue}")
        print(f"Total quantity  : {total_quantity}")

        # Check duplicate business keys
        cur.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT cust_id
                FROM dw.dim_customer
                GROUP BY cust_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)

        duplicate_customer = cur.fetchone()[0]

        cur.execute("""
            SELECT COUNT(*)
            FROM (
                SELECT item_id
                FROM dw.dim_item
                GROUP BY item_id
                HAVING COUNT(*) > 1
            ) duplicates
        """)

        duplicate_item = cur.fetchone()[0]

        if duplicate_customer > 0 or duplicate_item > 0:
            raise ValueError("Duplicate business keys detected")

        print("NULL foreign keys : PASS")
        print("Duplicate keys    : PASS")


# =====================================================
# 9. MAIN TRANSFORMATION PROCESS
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

        # 1. Calendar dimension
        transform_dim_calendar(conn)

        # 2. Other dimensions
        transform_dim_customer(conn)
        transform_dim_item(conn)

        # 3. Fact table
        transform_fact_revenue(conn)

        # 4. Validation
        validate_transform(conn)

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
# 10. EXECUTION
# =====================================================

if __name__ == "__main__":
    transform_data()
