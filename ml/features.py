"""Shared feature engineering. Both training and inference call build_features()
so the model always sees the exact same transformation of raw customer data."""

import pandas as pd

NUMERIC_FEATURES = [
    "age",
    "tenure_months",
    "products_held",
    "avg_balance_3m",
    "balance_trend_pct",
    "txn_count_3m",
    "txn_trend_pct",
    "avg_txn_value",
    "complaints_90d",
    "days_since_last_txn",
    "digital_logins_30d",
    "credit_card_util_pct",
    "loan_emi_ratio",
]

CATEGORICAL_FEATURES = ["city_tier", "salary_credit_flag"]

# Columns that must NEVER be used as model features (identifiers, or would
# leak the outcome / are post-event). Kept here explicitly so it's easy to
# point to in a Q&A about leakage.
EXCLUDED_COLUMNS = [
    "customer_id",
    "name",
    "gender",  # excluded from the model to avoid discriminatory proxying
    "relationship_manager_id",
    "avg_balance_prev_3m",  # raw pre-period value; trend_pct already encodes it
    "txn_count_prev_3m",
    "churned",  # target
]

FEATURE_COLUMNS = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def build_features(df: pd.DataFrame) -> pd.DataFrame:
    """Takes raw customer rows -> returns a numeric feature matrix ready for
    the model (one-hot encoded categoricals, consistent column order)."""
    df = df.copy()

    if "balance_trend_pct" not in df.columns and {
        "avg_balance_3m",
        "avg_balance_prev_3m",
    }.issubset(df.columns):
        df["balance_trend_pct"] = (
            (df["avg_balance_3m"] - df["avg_balance_prev_3m"])
            / df["avg_balance_prev_3m"].replace(0, 1)
        ) * 100

    if "txn_trend_pct" not in df.columns and {
        "txn_count_3m",
        "txn_count_prev_3m",
    }.issubset(df.columns):
        df["txn_trend_pct"] = (
            (df["txn_count_3m"] - df["txn_count_prev_3m"])
            / df["txn_count_prev_3m"].replace(0, 1)
        ) * 100

    df["salary_credit_flag"] = df["salary_credit_flag"].astype(int)
    city_dummies = pd.get_dummies(df["city_tier"], prefix="city")
    for col in ["city_Tier1", "city_Tier2", "city_Tier3"]:
        if col not in city_dummies.columns:
            city_dummies[col] = 0

    X = pd.concat(
        [df[NUMERIC_FEATURES + ["salary_credit_flag"]], city_dummies[sorted(city_dummies.columns)]],
        axis=1,
    )
    return X
