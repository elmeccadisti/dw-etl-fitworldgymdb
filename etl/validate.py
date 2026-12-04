
"""
VALIDATE stage

Validates:
1. Row counts between staging DW and final DW
2. Fact grain
3. Revenue totals
4. Referential integrity
5. Duplicate business keys
6. NULL values
"""

from etl.db import get_connection


# =====================================================
# 1. HELPER FUNCTIONS
# =====================================================

def get_value(conn, query, params=None):
    cur = conn.cursor()
    cur.execute(query, params or ())
    result = cur.fetchone()[0]
    cur.close()
    return result


def get_row_count(conn, table):
    return get_value(
        conn,
        f"SELECT COUNT(*) FROM {table}"
    )


# =====================================================
# 2. ROW COUNT VALIDATION
# =====================================================

def validate_row_count(staging_conn, dw_conn):
    print("\n[1] ROW COUNT VALIDATION")

    tables = [
        "dim_calendar",
        "dim_customer",
        "dim_item",
        "fact_revenue"
    ]

    all_pass = True

    for table in tables:
        staging_count = get_row_count(
            staging_conn,
            f"dw.{table}"
        )

        dw_count = get_row_count(
            dw_conn,
            f"public.{table}"
        )

        status = staging_count == dw_count

        if not status:
            all_pass = False

        print(
            f"{table}: {'PASS' if status else 'FAIL'} "
            f"Staging: {staging_count} "
            f"DW: {dw_count}"
        )

    return all_pass


# =====================================================
# 3. FACT GRAIN VALIDATION
# =====================================================

def validate_fact_grain(staging_conn, dw_conn):
    print("\n[2] FACT GRAIN VALIDATION")

    expected_counts = {
        "Membership": get_value(
            staging_conn,
            """
            SELECT COUNT(*)
            FROM oltp.member
            WHERE msdatepayed IS NOT NULL
            """
        ),

        "Guest Pass": get_value(
            staging_conn,
            """
            SELECT COUNT(*)
            FROM oltp.one_day_guest_pass
            """
        ),

        "Merchandise": get_value(
            staging_conn,
            """
            SELECT COUNT(*)
            FROM oltp.sold_via
            """
        ),

        "Special Event": get_value(
            staging_conn,
            """
            SELECT COUNT(*)
            FROM dw.fact_revenue f
            JOIN dw.dim_item i
                ON f.item_key = i.item_key
            WHERE i.category = 'Special Event'
            """
        )
    }

    category_filter = {
        "Membership": "Membership",
        "Guest Pass": "One Day Pass",
        "Merchandise": "Merchandise",
        "Special Event": "Special Event"
    }

    all_pass = True

    for category, expected in expected_counts.items():
        actual = get_value(
            dw_conn,
            """
            SELECT COUNT(*)
            FROM public.fact_revenue f
            JOIN public.dim_item i
                ON f.item_key = i.item_key
            WHERE i.category = %s
            """,
            (category_filter[category],)
        )

        status = expected == actual

        if not status:
            all_pass = False

        print(
            f"{category}: {'PASS' if status else 'FAIL'} "
            f"Expected: {expected} Actual: {actual}"
        )

    expected_total = sum(expected_counts.values())

    actual_total = get_value(
        dw_conn,
        """
        SELECT COUNT(*)
        FROM public.fact_revenue
        """
    )

    total_status = expected_total == actual_total

    if not total_status:
        all_pass = False

    print(
        f"TOTAL FACT GRAIN: {'PASS' if total_status else 'FAIL'} "
        f"Expected: {expected_total} Actual: {actual_total}"
    )

    return all_pass


# =====================================================
# 4. REVENUE VALIDATION
# =====================================================

def validate_revenue(staging_conn, dw_conn):
    print("\n[3] REVENUE VALIDATION")

    expected_revenue = {
        "Membership": get_value(
            staging_conn,
            """
            SELECT COALESCE(SUM(mp.mshpprice), 0)
            FROM oltp.member m
            JOIN oltp.membership mp
                ON m.mshpid = mp.mshpid
            WHERE m.msdatepayed IS NOT NULL
            """
        ),

        "Guest Pass": get_value(
            staging_conn,
            """
            SELECT COALESCE(SUM(pc.price), 0)
            FROM oltp.one_day_guest_pass gp
            JOIN oltp.one_day_pass_category pc
                ON gp.passcatid = pc.passcatid
            """
        ),

        "Merchandise": get_value(
            staging_conn,
            """
            SELECT COALESCE(
                SUM(sv.quantity * m.mrchprice), 0
            )
            FROM oltp.sold_via sv
            JOIN oltp.merchandise m
                ON sv.mrchid = m.mrchid
            """
        ),

        "Special Event": get_value(
            staging_conn,
            """
            SELECT COALESCE(SUM(f.amount), 0)
            FROM dw.fact_revenue f
            JOIN dw.dim_item i
                ON f.item_key = i.item_key
            WHERE i.category = 'Special Event'
            """
        )
    }

    category_filter = {
        "Membership": "Membership",
        "Guest Pass": "One Day Pass",
        "Merchandise": "Merchandise",
        "Special Event": "Special Event"
    }

    all_pass = True

    for category, expected in expected_revenue.items():
        actual = get_value(
            dw_conn,
            """
            SELECT COALESCE(SUM(f.amount), 0)
            FROM public.fact_revenue f
            JOIN public.dim_item i
                ON f.item_key = i.item_key
            WHERE i.category = %s
            """,
            (category_filter[category],)
        )

        status = float(expected) == float(actual)

        if not status:
            all_pass = False

        print(
            f"{category}: {'PASS' if status else 'FAIL'} "
            f"Expected: {expected} Actual: {actual}"
        )

    expected_total = sum(
        float(value)
        for value in expected_revenue.values()
    )

    actual_total = get_value(
        dw_conn,
        """
        SELECT COALESCE(SUM(amount), 0)
        FROM public.fact_revenue
        """
    )

    total_status = (
        round(expected_total, 2) == round(float(actual_total), 2)
    )

    if not total_status:
        all_pass = False

    print(
        f"TOTAL REVENUE: {'PASS' if total_status else 'FAIL'} "
        f"Expected: {expected_total:.2f} "
        f"Actual: {float(actual_total):.2f}"
    )

    return all_pass


# =====================================================
# 5. REFERENTIAL INTEGRITY VALIDATION
# =====================================================

def validate_referential_integrity(dw_conn):
    print("\n[4] REFERENTIAL INTEGRITY VALIDATION")

    checks = {
        "Calendar FK": """
            SELECT COUNT(*)
            FROM public.fact_revenue f
            LEFT JOIN public.dim_calendar d
                ON f.calendar_key = d.calendar_key
            WHERE d.calendar_key IS NULL
        """,

        "Customer FK": """
            SELECT COUNT(*)
            FROM public.fact_revenue f
            LEFT JOIN public.dim_customer d
                ON f.cust_key = d.cust_key
            WHERE d.cust_key IS NULL
        """,

        "Item FK": """
            SELECT COUNT(*)
            FROM public.fact_revenue f
            LEFT JOIN public.dim_item d
                ON f.item_key = d.item_key
            WHERE d.item_key IS NULL
        """
    }

    all_pass = True

    for name, query in checks.items():
        invalid_count = get_value(dw_conn, query)

        status = invalid_count == 0

        if not status:
            all_pass = False

        print(
            f"{name}: {'PASS' if status else 'FAIL'} "
            f"Invalid rows: {invalid_count}"
        )

    return all_pass


# =====================================================
# 6. DUPLICATE BUSINESS KEY VALIDATION
# =====================================================

def validate_duplicates(dw_conn):
    print("\n[5] DUPLICATE VALIDATION")

    checks = {
        "dim_calendar": """
            SELECT COUNT(*)
            FROM (
                SELECT calendar_key
                FROM public.dim_calendar
                GROUP BY calendar_key
                HAVING COUNT(*) > 1
            ) duplicate_data
        """,

        "dim_customer": """
            SELECT COUNT(*)
            FROM (
                SELECT cust_id
                FROM public.dim_customer
                GROUP BY cust_id
                HAVING COUNT(*) > 1
            ) duplicate_data
        """,

        "dim_item": """
            SELECT COUNT(*)
            FROM (
                SELECT item_id
                FROM public.dim_item
                GROUP BY item_id
                HAVING COUNT(*) > 1
            ) duplicate_data
        """
    }

    all_pass = True

    for table, query in checks.items():
        duplicate_count = get_value(dw_conn, query)

        status = duplicate_count == 0

        if not status:
            all_pass = False

        print(
            f"{table}: {'PASS' if status else 'FAIL'} "
            f"Duplicates: {duplicate_count}"
        )

    return all_pass


# =====================================================
# 7. NULL VALUE VALIDATION
# =====================================================

def validate_null_values(dw_conn):
    print("\n[6] NULL VALUE VALIDATION")

    checks = {
        "dim_calendar": """
            SELECT COUNT(*)
            FROM public.dim_calendar
            WHERE calendar_key IS NULL
               OR full_date IS NULL
        """,

        "dim_customer": """
            SELECT COUNT(*)
            FROM public.dim_customer
            WHERE cust_key IS NULL
               OR cust_id IS NULL
        """,

        "dim_item": """
            SELECT COUNT(*)
            FROM public.dim_item
            WHERE item_key IS NULL
               OR item_id IS NULL
        """,

        "fact_revenue": """
            SELECT COUNT(*)
            FROM public.fact_revenue
            WHERE calendar_key IS NULL
               OR cust_key IS NULL
               OR item_key IS NULL
               OR amount IS NULL
               OR quant IS NULL
        """
    }

    all_pass = True

    for table, query in checks.items():
        null_count = get_value(dw_conn, query)

        status = null_count == 0

        if not status:
            all_pass = False

        print(
            f"{table}: {'PASS' if status else 'FAIL'} "
            f"NULL rows: {null_count}"
        )

    return all_pass


# =====================================================
# 8. MAIN VALIDATION
# =====================================================

def validate_data():
    staging_conn = None
    dw_conn = None

    try:
        staging_conn = get_connection("staging_db")
        dw_conn = get_connection("dw_db")

        print("=" * 50)
        print("START VALIDATION")
        print("=" * 50)

        results = []

        results.append(
            validate_row_count(staging_conn, dw_conn)
        )

        results.append(
            validate_fact_grain(staging_conn, dw_conn)
        )

        results.append(
            validate_revenue(staging_conn, dw_conn)
        )

        results.append(
            validate_referential_integrity(dw_conn)
        )

        results.append(
            validate_duplicates(dw_conn)
        )

        results.append(
            validate_null_values(dw_conn)
        )

        print("\n" + "=" * 50)

        if all(results):
            print("VALIDATION SUCCESSFUL")
        else:
            print("VALIDATION FAILED")

        print("=" * 50)

        return all(results)

    except Exception as error:
        print(f"\nVALIDATION ERROR: {error}")
        raise

    finally:
        if staging_conn:
            staging_conn.close()

        if dw_conn:
            dw_conn.close()


if __name__ == "__main__":
    validate_data()
