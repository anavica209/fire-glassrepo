"""SQLAlchemy Core with async connections pool"""
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    Index,
    Integer,
    JSON,
    MetaData,
    Table,
    Text,
)
from sqlalchemy.ext.asyncio import create_async_engine

from app.core.config import DATABASE_URL
from app.core.constants import READING_FLOW_SECTION_COUNT

engine = create_async_engine(DATABASE_URL, pool_pre_ping=True)
metadata = MetaData()

section_time_events = Table(
    "section_time_events",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("user_key", Text, nullable=False),
    Column("username", Text, nullable=False),
    Column("section", Integer, nullable=False),
    Column("duration_seconds", Float, nullable=False),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        f"section BETWEEN 1 AND {READING_FLOW_SECTION_COUNT}",
        name="section_range",
    ),
)

chatbot_turn_events = Table(
    "chatbot_turn_events",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("prompt", Text, nullable=False),
    Column("answer", Text, nullable=False),
    Column("context_found", Boolean, nullable=False),
    Column("context_passage_count", Integer, nullable=False),
    Column("context_precision", Float, nullable=True),
    Column("context_passage_metrics", JSON, nullable=False),
    Column("input_tokens", Integer, nullable=True),
    Column("output_tokens", Integer, nullable=True),
    Column("recorded_at", DateTime(timezone=True), nullable=False),
    CheckConstraint(
        "context_passage_count >= 0",
        name="context_passage_count_nonnegative",
    ),
    CheckConstraint(
        "input_tokens IS NULL OR input_tokens >= 0",
        name="input_tokens_nonnegative",
    ),
    CheckConstraint(
        "output_tokens IS NULL OR output_tokens >= 0",
        name="output_tokens_nonnegative",
    ),
)
Index("ix_chatbot_turn_events_recorded_at", chatbot_turn_events.c.recorded_at)
