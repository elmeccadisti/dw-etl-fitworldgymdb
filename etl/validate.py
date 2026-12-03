
"""
VALIDATION stage

Source:
    staging_db.oltp
    staging_db.dw

Target:
    dw_db.public

Checks:
    1. Row count
    2. Fact grain
    3. Revenue totals
    4. Referential integrity
    5. Duplicate business keys
    6. Required NULL values
"""

from decimal import Decimal

from psycopg2 import sql

from etl.db import get_connection


# =====================================================
# 1. CONFIGURATION
# =====================================================

TABLES = [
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

FACT_GRAIN_CHECKS = [
    (
        "fact_membership_sales",
        """
        SELECT COUNT(*)
        FROM oltp.member
        WHERE msdatepayed IS NOT NULL
        """
    ),
    (
        "fact_guest_pass_sales",
        """
        SELECT COUNT(*)
        FROM oltp.one_day_guest_pass
        """
    ),
    (
        "fact_merchandise_sales",
        """
        SELECT COUNT(*)
        FROM oltp.sold_via
        """
    ),
    (
        "fact_event_sales",
        """
        SELECT COUNT(*)
        FROM dw.fact_event_sales
        """
    )
]


# =====================================================
# 2. HELPER FUNCTIONS
# =====================================================

def get_value(conn, query):
    with conn.cursor() as cur:
        cur.execute(query)
        return cur.fetchone()[0]


def print_result(name, passed, detail=""):
    status = "PASS" if passed else "FAIL"

    print(f"{name}: {status}")

    if detail:
        print(f"  {detail}")


# =====================================================
# 3. ROW COUNT VALIDATION
# =====================================================

def validate_row_counts(staging_conn, dw_conn):

    print("\n[1] ROW COUNT VALIDATION")

    all_passed = True

    for table in TABLES:

        staging_count = get_value(
            staging_conn,
            sql.SQL(
                "SELECT COUNT(*) FROM dw.{}"
            ).format(sql.Identifier(table))
        )

        dw_count = get_value(
            dw_conn,
            sql.SQL(
                "SELECT COUNT(*) FROM public.{}"
            ).format(sql.Identifier(table))
        )

        passed = staging_count == dw_count

        print_result(
            table,
            passed,
            f"Staging: {staging_count}, DW: {dw_count}"
        )

        if not passed:
            all_passed = False

    if not all_passed:
        raise ValueError("Row count validation failed.")


# =====================================================
# 4. FACT GRAIN VALIDATION
# =====================================================

def validate_fact_grain(staging_conn, dw_conn):

    print("\n[2] FACT GRAIN VALIDATION")

    all_passed = True

    for table, source_query in FACT_GRAIN_CHECKS:

        expected_count = get_value(
            staging_conn,
            source_query
        )

        actual_count = get_value(
            dw_conn,
            sql.SQL(
                "SELECT COUNT(*) FROM public.{}"
            ).format(sql.Identifier(table))
        )

        passed = expected_count == actual_count

        print_result(
            table,
            passed,
            f"Expected: {expected_count}, Actual: {actual_count}"
        )

        if not passed:
            all_passed = False

    if not all_passed:
        raise ValueError("Fact grain validation failed.")


# =====================================================
# 5. REVENUE VALIDATION
# =====================================================

def validate_revenue(staging_conn, dw_conn):

    print("\n[3] REVENUE VALIDATION")

    # Expected revenue from OLTP source

    expected_membership = get_value(
        staging_conn,
        """
        SELECT COALESCE(SUM(ms.mshpprice), 0)
        FROM oltp.member m
        JOIN oltp.membership ms
            ON m.mshpid = ms.mshpid
        WHERE m.msdatepayed IS NOT NULL
        """
    )

    expected_guest_pass = get_value(
        staging_conn,
        """
        SELECT COALESCE(SUM(pc.price), 0)
        FROM oltp.one_day_guest_pass gp
        JOIN oltp.one_day_pass_category pc
            ON gp.passcatid = pc.passcatid
        """
    )

    expected_merchandise = get_value(
        staging_conn,
        """
        SELECT COALESCE(
            SUM(sv.quantity * m.mrchprice), 0
        )
        FROM oltp.sold_via sv
        JOIN oltp.merchandise m
            ON sv.mrchid = m.mrchid
        """
    )

    # Special Events comes from the Excel source.
    # Compare staging DW with final DW.

    expected_event = get_value(
        staging_conn,
        """
        SELECT COALESCE(SUM(amount_charged), 0)
        FROM dw.fact_event_sales
        """
    )

    expected_totals = {
        "Membership": expected_membership,
        "Guest Pass": expected_guest_pass,
        "Merchandise": expected_merchandise,
        "Special Events": expected_event
    }

    target_queries = {
        "Membership": """
            SELECT COALESCE(SUM(membership_amount), 0)
            FROM public.fact_membership_sales
        """,
        "Guest Pass": """
            SELECT COALESCE(SUM(sales_amount), 0)
            FROM public.fact_guest_pass_sales
        """,
        "Merchandise": """
            SELECT COALESCE(SUM(sales_amount), 0)
            FROM public.fact_merchandise_sales
        """,
        "Special Events": """
            SELECT COALESCE(SUM(amount_charged), 0)
            FROM public.fact_event_sales
        """
    }

    all_passed = True

    actual_totals = {}

    for category, query in target_queries.items():

        actual = get_value(dw_conn, query)
        expected = expected_totals[category]

        passed = actual == expected

        print_result(
            category,
            passed,
            f"Expected: {expected}, Actual: {actual}"
        )

        actual_totals[category] = actual

        if not passed:
            all_passed = False

    expected_total = sum(
        expected_totals.values(), Decimal("0")
    )

    actual_total = sum(
        actual_totals.values(), Decimal("0")
    )

    total_passed = actual_total == expected_total

    print_result(
        "TOTAL REVENUE",
        total_passed,
        f"Expected: {expected_total}, Actual: {actual_total}"
    )

    if not all_passed or not total_passed:
        raise ValueError("Revenue validation failed.")


# =====================================================
# 6. REFERENTIAL INTEGRITY VALIDATION
# =====================================================

def validate_referential_integrity(dw_conn):

    print("\n[4] REFERENTIAL INTEGRITY VALIDATION")

    checks = [
        (
            "fact_membership_sales -> dim_date",
            """
            SELECT COUNT(*)
            FROM public.fact_membership_sales f
            LEFT JOIN public.dim_date d
                ON f.date_key = d.date_key
            WHERE d.date_key IS NULL
            """
        ),
        (
            "fact_membership_sales -> dim_member",
            """
            SELECT COUNT(*)
            FROM public.fact_membership_sales f
            LEFT JOIN public.dim_member d
                ON f.member_key = d.member_key
            WHERE d.member_key IS NULL
            """
        ),
        (
            "fact_membership_sales -> dim_membership",
            """
            SELECT COUNT(*)
            FROM public.fact_membership_sales f
            LEFT JOIN public.dim_membership d
                ON f.membership_key = d.membership_key
            WHERE d.membership_key IS NULL
            """
        ),
        (
            "fact_guest_pass_sales -> dimensions",
            """
            SELECT COUNT(*)
            FROM public.fact_guest_pass_sales f
            LEFT JOIN public.dim_date d
                ON f.date_key = d.date_key
            LEFT JOIN public.dim_member m
                ON f.member_key = m.member_key
            LEFT JOIN public.dim_pass_category p
                ON f.pass_category_key = p.pass_category_key
            WHERE d.date_key IS NULL
               OR m.member_key IS NULL
               OR p.pass_category_key IS NULL
            """
        ),
        (
            "fact_merchandise_sales -> dimensions",
            """
            SELECT COUNT(*)
            FROM public.fact_merchandise_sales f
            LEFT JOIN public.dim_date d
                ON f.date_key = d.date_key
            LEFT JOIN public.dim_member m
                ON f.member_key = m.member_key
            LEFT JOIN public.dim_merchandise p
                ON f.merchandise_key = p.merchandise_key
            WHERE d.date_key IS NULL
               OR m.member_key IS NULL
               OR p.merchandise_key IS NULL
            """
        ),
        (
            "fact_event_sales -> dimensions",
            """
            SELECT COUNT(*)
            FROM public.fact_event_sales f
            LEFT JOIN public.dim_date d
                ON f.date_key = d.date_key
            LEFT JOIN public.dim_corporate_customer c
                ON f.corporate_customer_key =
                   c.corporate_customer_key
            LEFT JOIN public.dim_event_type e
                ON f.event_type_key = e.event_type_key
            WHERE d.date_key IS NULL
               OR c.corporate_customer_key IS NULL
               OR e.event_type_key IS NULL
            """
        )
    ]

    all_passed = True

    for name, query in checks:

        missing = get_value(dw_conn, query)
        passed = missing == 0

        print_result(
            name,
            passed,
            f"Missing references: {missing}"
        )

        if not passed:
            all_passed = False

    if not all_passed:
        raise ValueError("Referential integrity validation failed.")


# =====================================================
# 7. DUPLICATE VALIDATION
# =====================================================

def validate_duplicates(dw_conn):

    print("\n[5] DUPLICATE BUSINESS KEY VALIDATION")

    checks = [
        ("dim_member", "membid"),
        ("dim_membership", "mshpid"),
        ("dim_pass_category", "passcatid"),
        ("dim_merchandise", "mrchid"),
        ("dim_corporate_customer", "corporate_customer_id"),
        ("dim_event_type", "event_type_code"),
        ("dim_date", "date_key")
    ]

    all_passed = True

    with dw_conn.cursor() as cur:

        for table, column in checks:

            query = sql.SQL(
                """
                SELECT COUNT(*)
                FROM (
                    SELECT {}
                    FROM public.{}
                    GROUP BY {}
                    HAVING COUNT(*) > 1
                ) AS duplicates
                """
            ).format(
                sql.Identifier(column),
                sql.Identifier(table),
                sql.Identifier(column)
            )

            cur.execute(query)
            duplicate_count = cur.fetchone()[0]

            passed = duplicate_count == 0

            print_result(
                f"{table}.{column}",
                passed,
                f"Duplicate keys: {duplicate_count}"
            )

            if not passed:
                all_passed = False

    if not all_passed:
        raise ValueError("Duplicate validation failed.")


# =====================================================
# 8. NULL VALIDATION
# =====================================================

def validate_nulls(dw_conn):

    print("\n[6] REQUIRED NULL VALIDATION")

    checks = [
        ("dim_date", ["date_key", "full_date"]),
        ("dim_member", ["member_key", "membid"]),
        ("dim_membership", ["membership_key", "mshpid"]),
        ("dim_pass_category", ["pass_category_key", "passcatid"]),
        ("dim_merchandise", ["merchandise_key", "mrchid"]),
        ("dim_corporate_customer", [
            "corporate_customer_key",
            "corporate_customer_id"
        ]),
        ("dim_event_type", ["event_type_key", "event_type_code"]),
        ("fact_membership_sales", [
            "membership_sales_key",
            "date_key",
            "member_key",
            "membership_key",
            "membid"
        ]),
        ("fact_guest_pass_sales", [
            "guest_pass_sales_key",
            "date_key",
            "member_key",
            "pass_category_key",
            "passid",
            "pass_count"
        ]),
        ("fact_merchandise_sales", [
            "merchandise_sales_key",
            "date_key",
            "member_key",
            "merchandise_key",
            "strid",
            "quantity"
        ]),
        ("fact_event_sales", [
            "event_sales_key",
            "date_key",
            "corporate_customer_key",
            "event_type_key"
        ])
    ]

    all_passed = True

    with dw_conn.cursor() as cur:

        for table, columns in checks:

            null_conditions = sql.SQL(" OR ").join(
                sql.SQL("{} IS NULL").format(
                    sql.Identifier(column)
                )
                for column in columns
            )

            query = sql.SQL(
                "SELECT COUNT(*) FROM public.{} WHERE {}"
            ).format(
                sql.Identifier(table),
                null_conditions
            )

            cur.execute(query)
            null_count = cur.fetchone()[0]

            passed = null_count == 0

            print_result(
                table,
                passed,
                f"Rows with required NULL values: {null_count}"
            )

            if not passed:
                all_passed = False

    if not all_passed:
        raise ValueError("NULL validation failed.")


# =====================================================
# 9. MAIN VALIDATION PROCESS
# =====================================================

def validate_data():

    staging_conn = None
    dw_conn = None

    print("\n" + "=" * 55)
    print("START VALIDATION")
    print("=" * 55)

    try:
        staging_conn = get_connection("staging_db")
        dw_conn = get_connection("dw_db")

        validate_row_counts(staging_conn, dw_conn)
        validate_fact_grain(staging_conn, dw_conn)
        validate_revenue(staging_conn, dw_conn)
        validate_referential_integrity(dw_conn)
        validate_duplicates(dw_conn)
        validate_nulls(dw_conn)

        print("\n" + "=" * 55)
        print("VALIDATION SUCCESS")
        print("All validation checks passed.")
        print("=" * 55)

    except Exception as error:

        print("\n" + "=" * 55)
        print("VALIDATION FAILED")
        print(f"Error: {error}")
        print("=" * 55)

        raise

    finally:

        if staging_conn is not None:
            staging_conn.close()

        if dw_conn is not None:
            dw_conn.close()


if __name__ == "__main__":
    validate_data()
