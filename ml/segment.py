"""KMeans customer segmentation on behavioral features (not demographics,
to keep segments business-actionable and avoid discriminatory framing)."""

import os
import json
import joblib
import pandas as pd
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "customers.csv")
ARTIFACT_DIR = os.path.join(os.path.dirname(__file__), "artifacts")

SEGMENT_FEATURES = [
    "balance_trend_pct",
    "txn_trend_pct",
    "digital_logins_30d",
    "products_held",
    "complaints_90d",
]

K = 5


def label_cluster(centroid: dict) -> str:
    """Turn a cluster's centroid profile into a business-readable name."""
    balance_ok = centroid["balance_trend_pct"] > 0
    txn_ok = centroid["txn_trend_pct"] > 0
    engaged = centroid["digital_logins_30d"] > 6
    many_products = centroid["products_held"] > 2.3
    complaints_high = centroid["complaints_90d"] > 1.0

    if balance_ok and txn_ok and engaged and many_products:
        return "Loyal High-Value"
    if complaints_high:
        return "Frustrated / Service-Impacted"
    if not balance_ok and not txn_ok and not engaged:
        return "At-Risk Dormant"
    if not txn_ok or not balance_ok:
        return "Declining Engagement"
    if engaged and not many_products:
        return "Steady Low-Engagement"
    return "Stable / Monitor"


def main():
    df = pd.read_csv(DATA_PATH)
    X = df[SEGMENT_FEATURES].fillna(0)

    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    kmeans = KMeans(n_clusters=K, random_state=42, n_init=10)
    cluster_ids = kmeans.fit_predict(X_scaled)
    df["cluster_id"] = cluster_ids

    # Build human-readable label per cluster from its centroid (in original units)
    labels = {}
    centroid_profiles = {}
    for c in range(K):
        sub = df[df["cluster_id"] == c]
        centroid = sub[SEGMENT_FEATURES].mean().to_dict()
        label = label_cluster(centroid)
        # de-duplicate label collisions by appending a distinguishing suffix
        base_label = label
        suffix = 1
        while label in labels.values():
            suffix += 1
            label = f"{base_label} ({suffix})"
        labels[c] = label
        centroid_profiles[label] = {k: round(float(v), 2) for k, v in centroid.items()}
        centroid_profiles[label]["size"] = int(len(sub))
        centroid_profiles[label]["churn_rate"] = round(float(sub["churned"].mean()), 3)

    df["segment"] = df["cluster_id"].map(labels)

    df[["customer_id", "cluster_id", "segment"]].to_csv(
        os.path.join(ARTIFACT_DIR, "segments.csv"), index=False
    )
    with open(os.path.join(ARTIFACT_DIR, "segment_profiles.json"), "w") as f:
        json.dump(centroid_profiles, f, indent=2)
    joblib.dump({"kmeans": kmeans, "scaler": scaler, "features": SEGMENT_FEATURES},
                os.path.join(ARTIFACT_DIR, "segment_model.pkl"))

    print("Segment profiles:")
    print(json.dumps(centroid_profiles, indent=2))


if __name__ == "__main__":
    main()
