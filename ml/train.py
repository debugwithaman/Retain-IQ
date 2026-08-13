"""Train the RetainIQ churn model.

Two models are trained for comparison (Q&A: "why XGBoost over X"):
  - Logistic Regression: interpretable baseline
  - XGBoost: production model (better recall on the minority/churn class,
    still explainable via SHAP)

Class imbalance is handled via XGBoost's scale_pos_weight rather than
oversampling, so the training distribution stays realistic.
"""

import sys
import os
import json
import joblib
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import (
    roc_auc_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
)
import xgboost as xgb

sys.path.append(os.path.dirname(__file__))
from features import build_features, FEATURE_COLUMNS  # noqa: E402

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "customers.csv")
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")


def precision_at_k(y_true, y_score, k=100):
    order = pd.Series(y_score).sort_values(ascending=False).index[:k]
    return y_true.iloc[order].mean()


def main():
    df = pd.read_csv(DATA_PATH)
    X = build_features(df)
    y = df["churned"].astype(int)

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    # --- Baseline: Logistic Regression ---
    scaler = StandardScaler()
    X_train_scaled = scaler.fit_transform(X_train)
    X_test_scaled = scaler.transform(X_test)
    logreg = LogisticRegression(max_iter=1000, class_weight="balanced")
    logreg.fit(X_train_scaled, y_train)
    lr_probs = logreg.predict_proba(X_test_scaled)[:, 1]

    # --- Production model: XGBoost ---
    scale_pos_weight = (y_train == 0).sum() / max((y_train == 1).sum(), 1)
    xgb_model = xgb.XGBClassifier(
        n_estimators=250,
        max_depth=4,
        learning_rate=0.08,
        subsample=0.9,
        colsample_bytree=0.9,
        scale_pos_weight=scale_pos_weight,
        eval_metric="logloss",
        random_state=42,
    )
    xgb_model.fit(X_train, y_train)
    xgb_probs = xgb_model.predict_proba(X_test)[:, 1]
    xgb_preds = (xgb_probs >= 0.5).astype(int)

    metrics = {
        "logreg": {
            "roc_auc": round(roc_auc_score(y_test, lr_probs), 4),
        },
        "xgboost": {
            "roc_auc": round(roc_auc_score(y_test, xgb_probs), 4),
            "precision": round(precision_score(y_test, xgb_preds), 4),
            "recall": round(recall_score(y_test, xgb_preds), 4),
            "f1": round(f1_score(y_test, xgb_preds), 4),
            "precision_at_top_100": round(
                float(precision_at_k(y_test.reset_index(drop=True), xgb_probs, 100)), 4
            ),
        },
    }

    print(json.dumps(metrics, indent=2))
    print("\nXGBoost classification report:\n")
    print(classification_report(y_test, xgb_preds))

    os.makedirs(ARTIFACT_DIR, exist_ok=True)
    joblib.dump(xgb_model, os.path.join(ARTIFACT_DIR, "churn_model.pkl"))
    joblib.dump(scaler, os.path.join(ARTIFACT_DIR, "scaler.pkl"))  # kept for the LR baseline
    with open(os.path.join(ARTIFACT_DIR, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    with open(os.path.join(ARTIFACT_DIR, "feature_columns.json"), "w") as f:
        json.dump(list(X.columns), f, indent=2)

    print(f"\nSaved model + metrics to {ARTIFACT_DIR}/")


if __name__ == "__main__":
    main()
