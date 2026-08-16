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


@app.get("/customers")
def list_customers(
    db: Session = Depends(get_db),
    risk_tier: Optional[str] = None,
    segment: Optional[str] = None,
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
    if search:
        q = q.filter((Customer.customer_id.ilike(f"%{search}%")) | (Customer.name.ilike(f"%{search}%")))

    q = q.order_by(Prediction.churn_probability.desc()).limit(limit)
    results = []
    for c, p, s in q.all():
        results.append({
            "customer_id": c.customer_id, "name": c.name, "risk_tier": p.risk_tier,
            "churn_probability": round(p.churn_probability, 4), "segment": s.segment,
            "products_held": c.products_held, "city_tier": c.city_tier,
        })
    return results


@app.get("/customers/{customer_id}")
def get_customer(customer_id: str, db: Session = Depends(get_db)):
    c = db.query(Customer).filter(Customer.customer_id == customer_id).first()
    if not c:
        raise HTTPException(status_code=404, detail="Customer not found")
    p = _latest_prediction(db, customer_id)
    s = _latest_segment(db, customer_id)
    return {
        "customer_id": c.customer_id, "name": c.name, "age": c.age, "city_tier": c.city_tier,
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
