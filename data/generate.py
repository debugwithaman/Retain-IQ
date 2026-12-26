"""
RetainIQ - Synthetic Banking Customer Data Generator
------------------------------------------------------
Generates a realistic dummy customer dataset for churn modeling.

DESIGN NOTE (important for defending this in Q&A):
Churn label definition used here: a customer is marked `churned = True` if,
as of the observation date, they have had near-zero transaction activity and
digital engagement for an extended period AND show a sustained decline in
balance/engagement trend. We do NOT use post-churn events (like account
closure date) as features -- that would be leakage. All features are
"as of a snapshot date", exactly what a bank would actually have on hand
before a customer leaves.

We generate customers in two latent groups (STAYERS and LEAVERS) with
different underlying behavioral distributions, then add noise. This makes
the model's SHAP explanations meaningful in a demo instead of random.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from faker import Faker
import random

SEED = 42
np.random.seed(SEED)
random.seed(SEED)
fake = Faker()
Faker.seed(SEED)

N_CUSTOMERS = 5000
CHURN_RATE = 0.22  # ~22% latent churners, realistic for a retail banking book

CITY_TIERS = ["Tier1", "Tier2", "Tier3"]
CITY_TIER_WEIGHTS = [0.45, 0.35, 0.20]

# Real Indian city names per tier - Tier1 = major metros, Tier2 = large
# established cities, Tier3 = smaller towns. Used for city-level dashboard
# breakdowns; city_tier is still the model feature, city name is display-only.
CITIES_BY_TIER = {
    "Tier1": ["Mumbai", "Delhi", "Bengaluru", "Chennai", "Hyderabad", "Pune", "Kolkata"],
    "Tier2": ["Jaipur", "Lucknow", "Coimbatore", "Indore", "Nagpur", "Ahmedabad", "Surat", "Bhopal"],
    "Tier3": ["Ranchi", "Raipur", "Guwahati", "Jodhpur", "Mysuru", "Dehradun", "Amritsar"],
}
GENDERS = ["M", "F", "Other"]
GENDER_WEIGHTS = [0.49, 0.49, 0.02]
RM_IDS = [f"RM{str(i).zfill(2)}" for i in range(1, 13)]


def clip(x, lo, hi):
    return np.clip(x, lo, hi)


def generate_customer(customer_id: str, is_churner: bool) -> dict:
    age = int(clip(np.random.normal(38, 12), 21, 75))
    tenure_months = int(clip(np.random.exponential(40) + 3, 3, 240))
    city_tier = np.random.choice(CITY_TIERS, p=CITY_TIER_WEIGHTS)
    city = np.random.choice(CITIES_BY_TIER[city_tier])
    gender = np.random.choice(GENDERS, p=GENDER_WEIGHTS)
    products_held = int(clip(np.random.poisson(2.2), 1, 6))
    rm_id = np.random.choice(RM_IDS)

    # Baseline behavioral levels scale loosely with tenure/products
    base_balance = clip(np.random.lognormal(mean=10.8, sigma=0.9), 2000, 5_000_000)
    base_txn_count = clip(np.random.poisson(18 + products_held * 3), 0, 120)
    base_txn_value = clip(np.random.lognormal(mean=7.5, sigma=0.8), 200, 200_000)

    # 18% of customers are "ambiguous" - behave partly like the other class.
    # Real banking data is never cleanly separable; this keeps the model
    # honest (expect ROC-AUC ~0.88-0.94, not a suspicious 1.0) and gives
    # SHAP something real to disagree about at the margins.
    ambiguous = np.random.random() < 0.32

    if is_churner:
        # LEAVERS: declining trend, low engagement, more complaints, dormancy
        sev = np.random.uniform(0.35, 1.0) if not ambiguous else np.random.uniform(0.0, 0.45)
        balance_prev = base_balance * np.random.uniform(1.05, 1.6)
        balance_now = balance_prev * (1 - sev * np.random.uniform(0.3, 0.75))
        txn_prev = base_txn_count * np.random.uniform(1.0, 2.0)
        txn_now = txn_prev * (1 - sev * np.random.uniform(0.4, 0.95))
        complaints_90d = np.random.poisson(0.4 + sev * 2.2)
        days_since_last_txn = int(clip(np.random.normal(15 + sev * 60, 22), 2, 180))
        digital_logins_30d = int(clip(np.random.poisson(1 + (1 - sev) * 7), 0, 60))
        salary_credit_flag = np.random.choice([True, False], p=[0.65 - sev * 0.35, 0.35 + sev * 0.35])
        credit_util = clip(np.random.normal(40 + sev * 30, 20), 0, 100)
        loan_emi_ratio = clip(np.random.normal(0.25 + sev * 0.18, 0.15), 0, 1.2)
    else:
        # STAYERS: stable/growing trend, healthy engagement
        risk = np.random.uniform(0.0, 0.4) if not ambiguous else np.random.uniform(0.3, 0.8)
        balance_prev = base_balance * np.random.uniform(0.85, 1.1)
        balance_now = balance_prev * (1 + (1 - risk) * np.random.uniform(0.0, 0.3) - risk * np.random.uniform(0.0, 0.25))
        txn_prev = base_txn_count * np.random.uniform(0.85, 1.1)
        txn_now = txn_prev * (1 + (1 - risk) * np.random.uniform(0.0, 0.25) - risk * np.random.uniform(0.0, 0.4))
        complaints_90d = np.random.poisson(0.15 + risk * 0.9)
        days_since_last_txn = int(clip(np.random.exponential(5 + risk * 25), 0, 90))
        digital_logins_30d = int(clip(np.random.poisson(9 - risk * 6), 0, 60))
        salary_credit_flag = np.random.choice([True, False], p=[0.72 - risk * 0.3, 0.28 + risk * 0.3])
        credit_util = clip(np.random.normal(35 + risk * 25, 20), 0, 100)
        loan_emi_ratio = clip(np.random.normal(0.20 + risk * 0.15, 0.12), 0, 1.0)

    # Independent measurement noise on top of the class signal - real bank
    # data always has this (seasonal spend spikes, one-off transfers, data
    # entry gaps) and it's what keeps the model from separating perfectly.
    balance_now *= np.random.normal(1.0, 0.18)
    balance_prev *= np.random.normal(1.0, 0.12)
    txn_now *= np.random.normal(1.0, 0.25)
    txn_prev *= np.random.normal(1.0, 0.15)
    complaints_90d = max(0, complaints_90d + np.random.choice([-1, 0, 0, 0, 1], p=[0.05, 0.55, 0.15, 0.15, 0.10]))
    days_since_last_txn = int(clip(days_since_last_txn + np.random.normal(0, 12), 0, 180))
    digital_logins_30d = int(clip(digital_logins_30d + np.random.normal(0, 4), 0, 60))
    credit_util = clip(credit_util + np.random.normal(0, 10), 0, 100)

    txn_count_3m = int(clip(txn_now, 0, 150))
    txn_count_prev_3m = int(clip(txn_prev, 0, 150))

    return {
        "customer_id": customer_id,
        "name": fake.name(),
        "age": age,
        "gender": gender,
        "city_tier": city_tier,
        "city": city,
        "tenure_months": tenure_months,
        "products_held": products_held,
        "avg_balance_3m": round(balance_now, 2),
        "avg_balance_prev_3m": round(balance_prev, 2),
        "txn_count_3m": txn_count_3m,
        "txn_count_prev_3m": txn_count_prev_3m,
        "avg_txn_value": round(base_txn_value, 2),
        "complaints_90d": int(complaints_90d),
        "days_since_last_txn": days_since_last_txn,
        "digital_logins_30d": digital_logins_30d,
        "salary_credit_flag": bool(salary_credit_flag),
        "credit_card_util_pct": round(credit_util, 1),
        "loan_emi_ratio": round(loan_emi_ratio, 2),
        "relationship_manager_id": rm_id,
        "churned": is_churner,
    }


def main():
    n_churn = int(N_CUSTOMERS * CHURN_RATE)
    n_stay = N_CUSTOMERS - n_churn
    labels = [True] * n_churn + [False] * n_stay
    random.shuffle(labels)

    rows = []
    for i, is_churner in enumerate(labels):
        cid = f"C{10000 + i}"
        rows.append(generate_customer(cid, is_churner))

    df = pd.DataFrame(rows)

    # Derived trend features (these carry most of the predictive signal)
    df["balance_trend_pct"] = (
        (df["avg_balance_3m"] - df["avg_balance_prev_3m"]) / df["avg_balance_prev_3m"]
    ).round(4) * 100
    df["txn_trend_pct"] = (
        (df["txn_count_3m"] - df["txn_count_prev_3m"])
        / df["txn_count_prev_3m"].replace(0, 1)
    ).round(4) * 100

    PROJECT_ROOT = Path(__file__).resolve().parent.parent
    DATA_PATH = PROJECT_ROOT / "data" / "customers.csv"

    DATA_PATH.parent.mkdir(parents=True, exist_ok=True)

    df.to_csv(DATA_PATH, index=False)

    print(f"Dataset saved successfully at: {DATA_PATH}")
    print(f"Generated {len(df)} customers -> data/customers.csv")
    print(f"Churn rate: {df['churned'].mean():.2%}")
    print(df.groupby("churned")[
        ["balance_trend_pct", "txn_trend_pct", "complaints_90d", "digital_logins_30d"]
    ].mean())


if __name__ == "__main__":
    main()
