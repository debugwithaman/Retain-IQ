from pydantic import BaseModel
from typing import Optional, List


class CustomerSummary(BaseModel):
    customer_id: str
    name: str
    risk_tier: Optional[str] = None
    churn_probability: Optional[float] = None
    segment: Optional[str] = None
    products_held: int
    city_tier: str

    class Config:
        from_attributes = True


class CustomerProfile(CustomerSummary):
    age: int
    tenure_months: int
    avg_balance_3m: float
    balance_trend_pct: float
    txn_count_3m: int
    txn_trend_pct: float
    complaints_90d: int
    days_since_last_txn: int
    digital_logins_30d: int
    credit_card_util_pct: float
    loan_emi_ratio: float
    relationship_manager_id: str


class InterventionCreate(BaseModel):
    customer_id: str
    action_taken: str
    notes: Optional[str] = None


class InterventionUpdate(BaseModel):
    status: str
    notes: Optional[str] = None


class InterventionOut(BaseModel):
    id: int
    customer_id: str
    action_taken: str
    status: str
    notes: Optional[str] = None

    class Config:
        from_attributes = True
