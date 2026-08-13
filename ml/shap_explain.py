"""Compute SHAP values for every customer and cache the top-5 reasons.
Precomputed in batch (not live per-request) so the demo UI stays fast."""

import sys
import os
import json
import joblib
import pandas as pd
import shap

sys.path.append(os.path.dirname(__file__))
from features import build_features  # noqa: E402

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "customers.csv")
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")

# Human-readable labels for feature names, used to build plain-English reasons
FEATURE_LABELS = {
    "age": "Customer age",
    "tenure_months": "Relationship tenure",
    "products_held": "Number of products held",
    "avg_balance_3m": "Current average balance",
    "balance_trend_pct": "Balance trend (last 3 months)",
    "txn_count_3m": "Recent transaction count",
    "txn_trend_pct": "Transaction frequency trend",
    "avg_txn_value": "Average transaction value",
    "complaints_90d": "Complaints filed (last 90 days)",
    "days_since_last_txn": "Days since last transaction",
    "digital_logins_30d": "Digital/app logins (last 30 days)",
    "credit_card_util_pct": "Credit card utilization",
    "loan_emi_ratio": "Loan EMI-to-income ratio",
    "salary_credit_flag": "Salary credited to this account",
}


def describe_reason(feature: str, value, shap_val: float) -> str:
    label = FEATURE_LABELS.get(feature, feature)
    direction = "increasing" if shap_val > 0 else "decreasing"
    if feature == "balance_trend_pct":
        return f"Balance {'declined' if value < 0 else 'grew'} {abs(value):.0f}% over 3 months"
    if feature == "txn_trend_pct":
        return f"Transaction frequency {'dropped' if value < 0 else 'rose'} {abs(value):.0f}%"
    if feature == "complaints_90d":
        return f"{int(value)} complaint(s) filed in the last 90 days"
    if feature == "days_since_last_txn":
        return f"No transaction in {int(value)} days"
    if feature == "digital_logins_30d":
        return f"Only {int(value)} app/digital logins in last 30 days" if value < 5 else f"{int(value)} digital logins in last 30 days"
    return f"{label} is {direction} churn risk (value: {value})"


def main():
    df = pd.read_csv(DATA_PATH)
    X = build_features(df)
    model = joblib.load(os.path.join(ARTIFACT_DIR, "churn_model.pkl"))

    explainer = shap.TreeExplainer(model)
    shap_values = explainer.shap_values(X)

    results = {}
    for i, cid in enumerate(df["customer_id"]):
        row_shap = shap_values[i]
        row_raw = df.iloc[i]
        contribs = list(zip(X.columns, row_shap, [row_raw.get(c, X.iloc[i][c]) for c in X.columns]))
        # top 5 by absolute impact, only positive (risk-increasing) ones surfaced as "reasons"
        top = sorted(contribs, key=lambda t: -abs(t[1]))[:5]
        reasons = [
            {
                "feature": f,
                "shap_value": round(float(v), 4),
                "value": (float(val) if isinstance(val, (int, float)) else str(val)),
                "direction": "increases_risk" if v > 0 else "decreases_risk",
                "description": describe_reason(f, val, v),
            }
            for f, v, val in top
        ]
        results[cid] = reasons

    with open(os.path.join(ARTIFACT_DIR, "shap_reasons.json"), "w") as f:
        json.dump(results, f, indent=2)

    print(f"Computed SHAP reasons for {len(results)} customers -> ml/artifacts/shap_reasons.json")
    sample_id = df[df["churned"]]["customer_id"].iloc[0]
    print(f"\nExample ({sample_id}):")
    for r in results[sample_id]:
        print(" -", r["description"])


if __name__ == "__main__":
    main()
