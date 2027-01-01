import json
from pathlib import Path

import joblib
import lightgbm as lgb
import mlflow
import numpy as np 
import pandas as pd
import psycopg2
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import(
    average_precision_score,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.preprocessing import OneHotEncoder,StandardScaler

DB_CONFIG = {
    "host": "localhost",
    "port": 5432,
    "dbname": "fraud_db",
    "user": "fraud_user",
    "password": "fraud_password",
}

CACHE_PATH=Path("data/processed/features.csv")
MODELS_DIR=Path("models")
MLFLOW_TRACKING_URI="sqlite:///mlflow.db"
EXPERIMENT_NAME="fraud-detection-paysim"

FP_COST=500.0
TRAIN_END_STEP=500
VAL_END_STEP=620

NUMERIC_COLS=[
    "amount",
    "hour_of_day",
    "orig_txn_count_prev",
    "orig_avg_amount_prev",
    "orig_amount_diff_from_avg",
    "orig_hours_since_prev_txn",
    "dest_txn_count_prev",
    "orig_txn_count_last_24h",
]

CAT_COLS=["txn_type"]
FEATURE_COLS=NUMERIC_COLS+CAT_COLS
TARGET_COL="is_fraud"

DTYPES = {
    "step": "int32",
    "txn_type": "category",
    "amount": "float32",
    "hour_of_day": "int8",
    "orig_txn_count_prev": "int32",
    "orig_avg_amount_prev": "float32",
    "orig_amount_diff_from_avg": "float32",
    "orig_hours_since_prev_txn": "int32",
    "dest_txn_count_prev": "int32",
    "orig_txn_count_last_24h": "int32",
    "is_fraud": "int8",
}

EXPORT_SQL ="""
    COPY(
        SELECT 
            step,
            txn_type,
            amount,
            hour_of_day,
            orig_txn_count_prev,
            orig_avg_amount_prev,
            orig_amount_diff_from_avg,
            orig_hours_since_prev_txn,
            dest_txn_count_prev,
            orig_txn_count_last_24h,
            is_fraud
        FROM transaction_features
    )TO STDOUT WITH (FORMAT CSV, HEADER)
"""

def export_features_if_missing():
    if CACHE_PATH.exists():
        print(f"Using cached dataset: {CACHE_PATH}")
        return 

    CACHE_PATH.parent.mkdir(parents=True,exist_ok=True)
    print("Exporting transaction_features from PostgreSQL via COPY...")
    conn=psycopg2.connect(**DB_CONFIG)
    try:
        with conn.cursor() as cur,open(CACHE_PATH,"w",encoding="utf-8",newline="") as f:
            cur.copy_expert(EXPORT_SQL,f)
    finally:
        conn.close()
    print(f"Export complete: {CACHE_PATH}")


if __name__=="__main__":
    export_features_if_missing()