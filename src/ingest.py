import io
import pandas as pd
import psycopg2

DB_CONGIG={
    "host":"localhost",
    "port":5432,
    "dbname":"fraud_db",
    "user":"fraud_user",
    "password":"fraud_password",
}

CSV_PATH="data/raw/paysim.csv"
CHUNK_SIZE=200_000

KEEP_COLS=[
    "step",
    "type",
    "amount",
    "nameOrig",
    "nameDest",
    "isFraud",
    "isFlaggedFraud",
]

COPY_SQL = """
    COPY transactions (
        step, txn_type, amount, name_orig, name_dest, is_fraud, is_flagged_fraud
    )
    FROM STDIN WITH (FORMAT CSV)
"""

def main():
    conn=psycopg2.connect(**DB_CONGIG)
    cur=conn.cursor()

    cur.execute("TRUNCATE TABLE transactions RESTART IDENTITY;")

    total_rows=0
    for chunk in pd.read_csv(CSV_PATH,usecols=KEEP_COLS,chunksize=CHUNK_SIZE):
        buffer=io.StringIO()
        chunk.to_csv(buffer,index=False,header=False)
        buffer.seek(0)

        cur.copy_expert(COPY_SQL,buffer)
        total_rows+=len(chunk)

        print(f"Loaded {total_rows} rows...")

    conn.commit()
    cur.close()
    conn.close()
    print("Ingestion complete")


if __name__=="__main__":
    main()

