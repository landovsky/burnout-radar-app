import os
from sqlalchemy import create_engine, MetaData, Table, Column, Integer, Float, String, Date, DateTime, UniqueConstraint

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "my_period.db")

engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)
metadata = MetaData()

daily_metrics = Table(
    "daily_metrics",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("date", Date, nullable=False),
    Column("source", String, nullable=False),  # 'fitbit', 'git', etc.
    Column("metric", String, nullable=False),   # 'sleep_deep_min', 'hrv_avg', 'resting_hr', 'commits', etc.
    Column("value", Float, nullable=False),
    UniqueConstraint("date", "source", "metric", name="uq_date_source_metric"),
)

tokens = Table(
    "tokens",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("provider", String, nullable=False, unique=True),  # 'fitbit'
    Column("access_token", String, nullable=False),
    Column("refresh_token", String, nullable=False),
    Column("expires_at", DateTime),
)


def init_db():
    metadata.create_all(engine)
