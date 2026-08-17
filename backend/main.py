import sys
import os
import json

sys.path.append(os.path.dirname(os.path.dirname(__file__)))

from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional

from database import get_db, engine
from models import Base, Customer, Prediction, SegmentAssignment, Intervention
from schemas import CustomerSummary, CustomerProfile, InterventionCreate, InterventionUpdate, InterventionOut
from genai.rules import recommend_action
from genai.generate import generate_recommendation_narrative
from rag.retrieve import retrieve as rag_retrieve

Base.metadata.create_all(bind=engine)

app = FastAPI(title="RetainIQ API", version="1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # demo-scoped; restrict to the deployed frontend origin in production
    allow_methods=["*"],
    allow_headers=["*"],
)

ROOT = os.path.dirname(os.path.dirname(__file__))
SHAP_PATH = os.path.join(ROOT, "ml", "artifacts", "shap_reasons.json")
SEGMENT_PROFILES_PATH = os.path.join(ROOT, "ml", "artifacts", "segment_profiles.json")
METRICS_PATH = os.path.join(ROOT, "ml", "artifacts", "metrics.json")

with open(SHAP_PATH) as f:
    SHAP_REASONS = json.load(f)
with open(SEGMENT_PROFILES_PATH) as f:
    SEGMENT_PROFILES = json.load(f)


def _latest_prediction(db: Session, customer_id: str):
    return (
        db.query(Prediction)
        .filter(Prediction.customer_id == customer_id)
        .order_by(Prediction.created_at.desc())
        .first()
    )


def _latest_segment(db: Session, customer_id: str):
    return (
        db.query(SegmentAssignment)
        .filter(SegmentAssignment.customer_id == customer_id)
        .order_by(SegmentAssignment.id.desc())
        .first()
    )


@app.get("/")
def root():
    return {"service": "RetainIQ API", "status": "ok"}

from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

@app.post("/auth/login")
def login(payload: LoginRequest):
    correct_user = os.environ.get("APP_USERNAME")
    correct_pass = os.environ.get("APP_PASSWORD")
    if payload.username == correct_user and payload.password == correct_pass:
        return {"success": True}
    raise HTTPException(status_code=401, detail="Invalid credentials")


@app.get("/dashboard/summary")
def dashboard_summary(db: Session = Depends(get_db)):
    total = db.query(Customer).count()
    risk_counts = dict(
        db.query(Prediction.risk_tier, func.count(Prediction.id)).group_by(Prediction.risk_tier).all()
    )
    high_risk_customers = (
        db.query(Customer, Prediction)
        .join(Prediction, Customer.customer_id == Prediction.customer_id)
        .filter(Prediction.risk_tier == "HIGH")
        .all()
    )
    revenue_at_risk = sum(c.avg_balance_3m for c, p in high_risk_customers)

    return {
        "total_customers": total,
        "risk_distribution": {
            "HIGH": risk_counts.get("HIGH", 0),
            "MEDIUM": risk_counts.get("MEDIUM", 0),
            "LOW": risk_counts.get("LOW", 0),
        },
        "estimated_balance_at_risk": round(revenue_at_risk, 2),
        "segment_profiles": SEGMENT_PROFILES,
        "model_metrics": _load_metrics(),
    }


def _load_metrics():
    if os.path.exists(METRICS_PATH):
        with open(METRICS_PATH) as f:
            return json.load(f)
    return {}


@app.get("/dashboard/age-analysis")
def age_analysis(db: Session = Depends(get_db)):
    """Buckets customers into age groups and reports churn rate + counts per
    bucket - used for the age-group bar chart on the dashboard."""
    rows = (
        db.query(Customer.age, Customer.churned)
        .all()
    )
    buckets = [
        ("18-25", 18, 25), ("26-35", 26, 35), ("36-45", 36, 45),
        ("46-55", 46, 55), ("56-65", 56, 65), ("66+", 66, 200),
    ]
    result = []
    for label, lo, hi in buckets:
        in_bucket = [r for r in rows if lo <= r.age <= hi]
        total = len(in_bucket)
        churned = sum(1 for r in in_bucket if r.churned)
        result.append({
            "age_group": label,
            "total_customers": total,
            "churned_count": churned,
            "churn_rate": round(churned / total, 4) if total else 0,
        })
    return result


@app.get("/dashboard/city-analysis")
def city_analysis(db: Session = Depends(get_db)):
    """City-level and tier-level risk breakdown - which specific cities
    within each tier have the highest concentration of at-risk customers."""
    rows = (
        db.query(Customer.city, Customer.city_tier, Prediction.risk_tier)
        .join(Prediction, Customer.customer_id == Prediction.customer_id)
        .all()
    )
    from collections import defaultdict
    city_stats = defaultdict(lambda: {"total": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0, "city_tier": ""})
    tier_stats = defaultdict(lambda: {"total": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0})

    for city, tier, risk in rows:
        city_stats[city]["total"] += 1
        city_stats[city][risk] += 1
        city_stats[city]["city_tier"] = tier
        tier_stats[tier]["total"] += 1
        tier_stats[tier][risk] += 1

    cities = []
    for city, s in city_stats.items():
        cities.append({
            "city": city, "city_tier": s["city_tier"], "total_customers": s["total"],
            "high_risk_count": s["HIGH"],
            "high_risk_pct": round(s["HIGH"] / s["total"] * 100, 1) if s["total"] else 0,
        })
    cities.sort(key=lambda c: -c["high_risk_pct"])

    tiers = []
    for tier, s in tier_stats.items():
        tiers.append({
            "city_tier": tier, "total_customers": s["total"],
            "high_risk_count": s["HIGH"],
            "high_risk_pct": round(s["HIGH"] / s["total"] * 100, 1) if s["total"] else 0,
        })
    tiers.sort(key=lambda t: t["city_tier"])

    return {"by_city": cities, "by_tier": tiers}


@app.get("/customers")
def list_customers(
    db: Session = Depends(get_db),
    risk_tier: Optional[str] = None,
    segment: Optional[str] = None,
    city: Optional[str] = None,
    search: Optional[str] = None,
    limit: int = 50,
):
    q = db.query(Customer, Prediction, SegmentAssignment).join(
        Prediction, Customer.customer_id == Prediction.customer_id
    ).join(
        SegmentAssignment, Customer.customer_id == SegmentAssignment.customer_id
    )
    if risk_tier:
        q = q.filter(Prediction.risk_tier == risk_tier.upper())
    if segment:
        q = q.filter(SegmentAssignment.segment == segment)
    if city:
        q = q.filter(Customer.city == city)
    if search:
        q = q.filter((Customer.customer_id.ilike(f"%{search}%")) | (Customer.name.ilike(f"%{search}%")))

    total = q.count()
    q = q.order_by(Prediction.churn_probability.desc()).limit(limit)
    results = []
    for c, p, s in q.all():
        results.append({
            "customer_id": c.customer_id, "name": c.name, "risk_tier": p.risk_tier,
            "churn_probability": round(p.churn_probability, 4), "segment": s.segment,
            "products_held": c.products_held, "city_tier": c.city_tier, "city": c.city,
        })
    return {"total": total, "results": results}


@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    p = _latest_prediction(db, customer_id)
    s = _latest_segment(db, customer_id)
    return {
        "customer_id": c.customer_id, "name": c.name, "age": c.age, "city_tier": c.city_tier, "city": c.city,
        "tenure_months": c.tenure_months, "products_held": c.products_held,
        "avg_balance_3m": c.avg_balance_3m, "balance_trend_pct": c.balance_trend_pct,
        "txn_count_3m": c.txn_count_3m, "txn_trend_pct": c.txn_trend_pct,
        "complaints_90d": c.complaints_90d, "days_since_last_txn": c.days_since_last_txn,
        "digital_logins_30d": c.digital_logins_30d, "credit_card_util_pct": c.credit_card_util_pct,
        "loan_emi_ratio": c.loan_emi_ratio, "relationship_manager_id": c.relationship_manager_id,
        "risk_tier": p.risk_tier if p else None,
        "churn_probability": round(p.churn_probability, 4) if p else None,
        "segment": s.segment if s else None,
    }


@app.get("/customers/{customer_id}/explain")
def explain_customer(customer_id: str, db: Session = Depends(get_db)):
    if customer_id not in SHAP_REASONS:
        raise HTTPException(status_code=404, detail="No explanation available for this customer")
    return {"customer_id": customer_id, "reasons": SHAP_REASONS[customer_id]}


@app.get("/customers/{customer_id}/segment")
def segment_customer(customer_id: str, db: Session = Depends(get_db)):
    s = _latest_segment(db, customer_id)
    if not s:
        raise HTTPException(status_code=404, detail="No segment assignment found")
    profile = SEGMENT_PROFILES.get(s.segment, {})
    return {"customer_id": customer_id, "segment": s.segment, "segment_profile": profile}


@app.get("/customers/{customer_id}/recommend")
def recommend(customer_id: str, use_ai: bool = Query(True), db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    p = _latest_prediction(db, customer_id)
    s = _latest_segment(db, customer_id)
    reasons = SHAP_REASONS.get(customer_id, [])

    rec = recommend_action(
        probability=p.churn_probability, shap_reasons=reasons,
        segment=s.segment if s else "", products_held=c.products_held,
    )

    response = {"customer_id": customer_id, "recommendation": rec}

    if use_ai:
        customer_ctx = {
            "customer_id": customer_id, "name": c.name,
            "segment": s.segment if s else "",
            "top_reason_description": reasons[0]["description"] if reasons else "elevated churn risk",
        }
        narrative = generate_recommendation_narrative(customer_ctx, rec)
        response["ai_narrative"] = narrative

    return response


@app.post("/rag/search")
def rag_search(query: str, top_k: int = 3):
    return {"query": query, "results": rag_retrieve(query, top_k=top_k)}


@app.post("/interventions", response_model=InterventionOut)
def create_intervention(payload: InterventionCreate, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.customer_id == payload.customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    intervention = Intervention(
        customer_id=payload.customer_id, action_taken=payload.action_taken, notes=payload.notes
    )
    db.add(intervention)
    db.commit()
    db.refresh(intervention)
    return intervention


@app.get("/interventions")
def list_interventions(db: Session = Depends(get_db), customer_id: Optional[str] = None):
    q = db.query(Intervention)
    if customer_id:
        q = q.filter(Intervention.customer_id == customer_id)
    return q.order_by(Intervention.created_at.desc()).limit(100).all()


@app.patch("/interventions/{intervention_id}", response_model=InterventionOut)
def update_intervention(intervention_id: int, payload: InterventionUpdate, db: Session = Depends(get_db)):
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail="Intervention not found")
    intervention.status = payload.status
    if payload.notes:
        intervention.notes = payload.notes
    db.commit()
    db.refresh(intervention)
    return intervention
