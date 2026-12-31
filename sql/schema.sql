CREATE TABLE IF NOT EXISTS transactions(
    txn_id BIGSERIAL PRIMARY KEY,
    step INT NOT NULL,
    txn_type VARCHAR(20) NOT NULL,
    amount NUMERIC(15,2) NOT NULL,
    name_orig VARCHAR(32) NOT NULL,
    name_dest VARCHAR(32) NOT NULL,
    is_fraud SMALLINT NOT NULL,
    is_flagged_fraud SMALLINT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_txn_orig_step ON transactions(name_orig,step);
CREATE INDEX IF NOT EXISTS idx_txn_dest_step ON transactions(name_dest,step);
CREATE INDEX IF NOT EXISTS idx_txn_step ON transactions(step);