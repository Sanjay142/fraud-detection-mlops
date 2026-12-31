DROP TABLE IF EXISTS transaction_features;

CREATE TABLE transaction_features AS
SELECT
    txn_id,
    step,
    txn_type,
    amount,
    name_orig,
    name_dest,
    is_fraud,

    -- Time-of-day pattern (PaySim step = 1 hour)
    (step % 24) AS hour_of_day,

    -- How many transactions this sender has made BEFORE this one
    COUNT(*) OVER w_orig AS orig_txn_count_prev,

    -- Sender's average amount BEFORE this transaction (0 if first txn)
    COALESCE(AVG(amount) OVER w_orig, 0) AS orig_avg_amount_prev,

    -- How far this amount spikes above the sender's historical average
    amount - COALESCE(AVG(amount) OVER w_orig, 0) AS orig_amount_diff_from_avg,

    -- Hours since sender's previous transaction (-1 if first txn)
    COALESCE(
        step - LAG(step) OVER (PARTITION BY name_orig ORDER BY step, txn_id),
        -1
    ) AS orig_hours_since_prev_txn,

    -- How many incoming transactions this recipient has received BEFORE this one
    COUNT(*) OVER w_dest AS dest_txn_count_prev,

    -- How many distinct/total outgoing txns from this sender in the last 24h (approx by step)
    COUNT(*) OVER (
        PARTITION BY name_orig
        ORDER BY step
        RANGE BETWEEN 24 PRECEDING AND 1 PRECEDING
    ) AS orig_txn_count_last_24h

FROM transactions
WINDOW
    w_orig AS (
        PARTITION BY name_orig
        ORDER BY step, txn_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ),
    w_dest AS (
        PARTITION BY name_dest
        ORDER BY step, txn_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    );

CREATE INDEX IF NOT EXISTS idx_feat_step ON transaction_features (step);