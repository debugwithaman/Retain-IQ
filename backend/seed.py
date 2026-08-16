"""Loads customers.csv + trained model outputs (predictions, SHAP-derived
risk tier, segments) into the database. Run once after ml/train.py,
ml/shap_explain.py, and ml/segment.py have produced their artifacts."""

import sys
import os
import json
import joblib
import pandas as pd

sys.path.append(os.path.dirname(os.path.dirname(__file__)))
from ml.features import build_features  # noqa: E402
from genai.rules import risk_tier  # noqa: E402

from database import engine, SessionLocal
from models import Base, Customer, Prediction, SegmentAssignment

ROOT = os.path.dirname(os.path.dirname(__file__))
DATA_PATH = os.path.join(ROOT, "data", "customers.csv")
ARTIFACT_DIR = os.path.join(ROOT, "ml", "artifacts")


def main():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()

    df = pd.read_csv(DATA_PATH)
    model = joblib.load(os.path.join(ARTIFACT_DIR, "churn_model.pkl"))
    X = build_features(df)
    probs = model.predict_proba(X)[:, 1]

    segments_df = pd.read_csv(os.path.join(ARTIFACT_DIR, "segments.csv"))
    seg_map = segments_df.set_index("customer_id")[["cluster_id", "segment"]].to_dict("index")

    for i, row in df.iterrows():
        db.add(Customer(
            customer_id=row["customer_id"], name=row["name"], age=int(row["age"]),
            gender=row["gender"], city_tier=row["city_tier"], city=row["city"], tenure_months=int(row["tenure_months"]),
            products_held=int(row["products_held"]), avg_balance_3m=float(row["avg_balance_3m"]),
            avg_balance_prev_3m=float(row["avg_balance_prev_3m"]), balance_trend_pct=float(row["balance_trend_pct"]),
            txn_count_3m=int(row["txn_count_3m"]), txn_count_prev_3m=int(row["txn_count_prev_3m"]),
            txn_trend_pct=float(row["txn_trend_pct"]), avg_txn_value=float(row["avg_txn_value"]),
            complaints_90d=int(row["complaints_90d"]), days_since_last_txn=int(row["days_since_last_txn"]),
            digital_logins_30d=int(row["digital_logins_30d"]), salary_credit_flag=bool(row["salary_credit_flag"]),
            credit_card_util_pct=float(row["credit_card_util_pct"]), loan_emi_ratio=float(row["loan_emi_ratio"]),
            relationship_manager_id=row["relationship_manager_id"], churned=bool(row["churned"]),
        ))

        prob = float(probs[i])
        db.add(Prediction(customer_id=row["customer_id"], churn_probability=prob, risk_tier=risk_tier(prob)))

        seg = seg_map.get(row["customer_id"])
        if seg:
            db.add(SegmentAssignment(customer_id=row["customer_id"], segment=seg["segment"], cluster_id=int(seg["cluster_id"])))

        if i % 1000 == 0:
            db.commit()
            print(f"  ...{i} customers seeded")

    db.commit()
    db.close()
    print(f"Seeded {len(df)} customers into the database.")


if __name__ == "__main__":
    main()
