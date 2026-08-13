"""
Deterministic Next-Best-Action rule engine.

THIS is the source of truth for what action gets taken - never the LLM.
The GenAI layer (generate.py) only narrates/explains this engine's output;
it cannot change the action, priority, or offer. This separation is the
central defensible design decision of the whole recommendation system.
"""

RISK_HIGH = "HIGH"
RISK_MEDIUM = "MEDIUM"
RISK_LOW = "LOW"


def risk_tier(probability: float) -> str:
    if probability >= 0.65:
        return RISK_HIGH
    if probability >= 0.35:
        return RISK_MEDIUM
    return RISK_LOW


# Offer/action catalog - the only things a recommendation is allowed to
# reference. The GenAI layer must select from here, never invent new ones.
ACTION_CATALOG = {
    "RM_CALL_URGENT": {
        "action": "Immediate relationship manager call",
        "priority": 1,
        "channel": "Phone / in-person",
    },
    "RESOLVE_COMPLAINTS_FIRST": {
        "action": "Escalate and resolve open complaints (SLA 48h), then RM follow-up",
        "priority": 1,
        "channel": "Service desk + phone",
    },
    "RM_REVIEW_OFFER": {
        "action": "RM relationship review with preferential retention offer",
        "priority": 1,
        "channel": "Phone / in-person",
    },
    "DIGITAL_ENGAGEMENT_NUDGE": {
        "action": "Digital engagement nudge campaign (app push + email)",
        "priority": 2,
        "channel": "App / Email",
    },
    "LOYALTY_OFFER_EMAIL": {
        "action": "Send loyalty/fee-waiver offer via email",
        "priority": 2,
        "channel": "Email",
    },
    "MONITOR": {
        "action": "No immediate action - continue standard monitoring",
        "priority": 3,
        "channel": "None",
    },
}

OFFER_CATALOG = {
    "FEE_WAIVER": "3-month account maintenance fee waiver",
    "RATE_BUMP": "Preferential savings interest rate for 6 months",
    "CARD_UPGRADE": "Complimentary credit card tier upgrade review",
    "LOAN_RESTRUCTURE": "Loan EMI restructuring consultation",
    "NONE": "No offer at this time",
}


def top_reason_category(shap_reasons: list) -> str:
    """Map the #1 SHAP reason to a coarse category the rule table understands."""
    if not shap_reasons:
        return "unknown"
    feature = shap_reasons[0]["feature"]
    mapping = {
        "complaints_90d": "complaints",
        "balance_trend_pct": "balance_decline",
        "txn_trend_pct": "engagement_decline",
        "digital_logins_30d": "engagement_decline",
        "days_since_last_txn": "dormancy",
        "credit_card_util_pct": "credit_stress",
        "loan_emi_ratio": "credit_stress",
    }
    return mapping.get(feature, "other")


def recommend_action(probability: float, shap_reasons: list, segment: str, products_held: int) -> dict:
    tier = risk_tier(probability)
    reason_cat = top_reason_category(shap_reasons)
    is_high_value = products_held >= 3 or segment == "Loyal High-Value"

    if tier == RISK_LOW:
        rule_id = "MONITOR"
        offer_id = "NONE"
    elif reason_cat == "complaints":
        rule_id = "RESOLVE_COMPLAINTS_FIRST"
        offer_id = "FEE_WAIVER" if is_high_value else "NONE"
    elif tier == RISK_HIGH and reason_cat in ("balance_decline", "dormancy") and is_high_value:
        rule_id = "RM_REVIEW_OFFER"
        offer_id = "RATE_BUMP"
    elif tier == RISK_HIGH and reason_cat == "credit_stress":
        rule_id = "RM_CALL_URGENT"
        offer_id = "LOAN_RESTRUCTURE"
    elif tier == RISK_HIGH:
        rule_id = "RM_CALL_URGENT"
        offer_id = "RATE_BUMP" if is_high_value else "FEE_WAIVER"
    elif tier == RISK_MEDIUM and reason_cat == "engagement_decline":
        rule_id = "DIGITAL_ENGAGEMENT_NUDGE"
        offer_id = "NONE"
    else:
        rule_id = "LOYALTY_OFFER_EMAIL"
        offer_id = "FEE_WAIVER"

    action = ACTION_CATALOG[rule_id]
    return {
        "rule_id": rule_id,
        "risk_tier": tier,
        "reason_category": reason_cat,
        "action": action["action"],
        "priority": action["priority"],
        "channel": action["channel"],
        "offer_id": offer_id,
        "offer": OFFER_CATALOG[offer_id],
    }


if __name__ == "__main__":
    demo = recommend_action(
        probability=0.82,
        shap_reasons=[{"feature": "txn_trend_pct"}, {"feature": "balance_trend_pct"}],
        segment="Frustrated / Service-Impacted",
        products_held=4,
    )
    import json
    print(json.dumps(demo, indent=2))
