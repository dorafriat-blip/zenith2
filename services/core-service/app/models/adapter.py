from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, TimestampMixin


class Adapter(Base, TimestampMixin):
    __tablename__ = "adapters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    type: Mapped[str] = mapped_column(String(64), nullable=False)
    state: Mapped[str] = mapped_column(String(32), nullable=False, default="disconnected")
    container_name: Mapped[str] = mapped_column(String(256), nullable=False)
    endpoint: Mapped[str] = mapped_column(String(512), nullable=False)
    metrics_endpoint: Mapped[str] = mapped_column(String(512), nullable=False)
    health_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    error_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_reconcile_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reconcile_interval_seconds: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    circuit_breaker_state: Mapped[str] = mapped_column(String(16), nullable=False, default="closed")
    config_secret_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)

    entities: Mapped[list["Entity"]] = relationship("Entity", back_populates="adapter", passive_deletes=True)
