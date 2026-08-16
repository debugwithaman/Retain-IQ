from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey
from sqlalchemy.orm import declarative_base
import datetime

Base = declarative_base()


class Customer(Base):
    __tablename__ = "customers"
    customer_id = Column(String, primary_key=True)
    name = Column(String)
    age = Column(Integer)
    gender = Column(String)
    city_tier = Column(String)
    city = Column(String)
    tenure_months = Column(Integer)
    products_held = Column(Integer)
    avg_balance_3m = Column(Float)
    avg_balance_prev_3m = Column(Float)
    balance_trend_pct = Column(Float)
    txn_count_3m = Column(Integer)
    txn_count_prev_3m = Column(Integer)
    txn_trend_pct = Column(Float)
    avg_txn_value = Column(Float)
    complaints_90d = Column(Integer)
    days_since_last_txn = Column(Integer)
    digital_logins_30d = Column(Integer)
    salary_credit_flag = Column(Boolean)
    credit_card_util_pct = Column(Float)
    loan_emi_ratio = Column(Float)
    relationship_manager_id = Column(String)
    churned = Column(Boolean)  # historical label, NOT shown as a "prediction" in UI


class Prediction(Base):
    __tablename__ = "predictions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String, ForeignKey("customers.customer_id"))
    churn_probability = Column(Float)
    risk_tier = Column(String)
    model_version = Column(String, default="xgb_v1")
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class SegmentAssignment(Base):
    __tablename__ = "segments"
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String, ForeignKey("customers.customer_id"))
    segment = Column(String)
    cluster_id = Column(Integer)


class Intervention(Base):
    __tablename__ = "interventions"
    id = Column(Integer, primary_key=True, autoincrement=True)
    customer_id = Column(String, ForeignKey("customers.customer_id"))
    action_taken = Column(String)
    status = Column(String, default="Open")  # Open, In Progress, Resolved-Retained, Resolved-Lost
    notes = Column(Text)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
