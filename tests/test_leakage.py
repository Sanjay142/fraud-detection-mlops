import psycopg2
import pytest

DB_CONFIG={
    "host":"localhost",
    "port":5432,
    "dbname":"fraud_db",
    "user":"fraud_user",
    "password":"fraud_password",
}

BANNED_COLUMNS = {
    "oldbalanceorg",
    "newbalanceorig",
    "oldbalancedest",
    "newbalancedest",
    "is_flagged_fraud",
}

FEATURE_COLUMNS = [
    "hour_of_day",
    "orig_txn_count_prev",
    "orig_avg_amount_prev",
    "orig_amount_diff_from_avg",
    "orig_hours_since_prev_txn",
    "dest_txn_count_prev",
    "orig_txn_count_last_24h",
]

@pytest.fixture(scope="module")

def db_conn():
    conn=psycopg2.connect(**DB_CONFIG)
    yield conn
    conn.close 

def test_no_leaky_or_banned_columns(db_conn):
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT column_name 
            FROM information_schema.columns
            WHERE table_schema='public' 
            AND table_name='transaction_features';
            """
        )
        columns={row[0].lower() for row in cur.fetchall()}

    overlap=columns & BANNED_COLUMNS
    assert not overlap, f"Banned columns found: {overlap}"

def test_no_null_engineered_features(db_conn):
    checks=[f"{col} IS NULL" for col in FEATURE_COLUMNS]
    where_clause= " OR ".join(checks)

    with db_conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM transaction_features WHERE {where_clause};")
        null_count=cur.fetchone()[0]

    assert null_count==0,f"Found {null_count} rows with NULL feature values"

def test_first_transaction_defaults(db_conn):
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM transaction_features
            WHERE orig_txn_count_prev=0
            AND (orig_avg_amount_prev <> 0 OR orig_hours_since_prev_txn <> -1);
            """
        )

        bad_rows=cur.fetchone()[0]

    assert bad_rows==0,f"Found {bad_rows} first-time senders with non-default history"

def test_sender_history_no_future_leakage(db_conn):
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT
                txn_id,
                step,
                name_orig,
                amount,
                orig_txn_count_prev,
                orig_avg_amount_prev,
                orig_amount_diff_from_avg,
                orig_hours_since_prev_txn,
                orig_txn_count_last_24h
            FROM transaction_features
            WHERE orig_txn_count_prev > 0
            LIMIT 25;
            """
        )
        samples=cur.fetchall()

        assert len(samples)>0, "Expected at least one repest sender to validate"

        for row in samples:
            (
                txn_id,
                step,
                name_orig,
                amount,
                count_prev,
                avg_prev,
                diff_avg,
                hours_prev,
                count_24h,
            ) = row
            cur.execute(
                """
                SELECT COUNT(*), COALESCE(AVG(amount), 0), MAX(step)
                FROM transactions
                WHERE name_orig = %s
                  AND step <= %s
                  AND (step < %s OR txn_id < %s);
                """,
                (name_orig, step, step, txn_id),
            )
            exp_count, exp_avg, exp_last_step = cur.fetchone()
            exp_diff = float(amount) - float(exp_avg)
            exp_hours = -1 if exp_last_step is None else step - exp_last_step

            cur.execute(
                """
                SELECT COUNT(*)
                FROM transactions
                WHERE name_orig = %s
                  AND step >= %s - 24
                  AND step <= %s - 1;
                """,
                (name_orig, step, step),
            )
            exp_24h = cur.fetchone()[0]

            assert count_prev == exp_count
            assert float(avg_prev) == pytest.approx(float(exp_avg), rel=1e-6, abs=1e-6)
            assert float(diff_avg) == pytest.approx(exp_diff, rel=1e-6, abs=1e-6)
            assert hours_prev == exp_hours
            assert count_24h == exp_24h

def test_recipient_history_no_future_leakage(db_conn):
    with db_conn.cursor() as cur:
        cur.execute(
            """
            SELECT txn_id,step,name_dest,dest_txn_count_prev
            FROM transaction_features
            WHERE dest_txn_count_prev>0
            LIMIT 25
            """
        )
        samples=cur.fetchall()

        assert len(samples)>0,"Expected at least one repeat recipient to valildate"

        for txn_id,step,name_dest,dest_count_prev in samples:
            cur.execute(
                """
                SELECT COUNT(*) 
                FROM transactions
                WHERE name_dest=%s
                AND step<=%s
                AND (step<%s OR txn_id <%s);
                """,
                (name_dest,step,step,txn_id)
            )
            exp_dest_count=cur.fetchone()[0]

            assert dest_count_prev==exp_dest_count