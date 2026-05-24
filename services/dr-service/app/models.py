"""DR service data models."""
from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, Index
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def _now() -> datetime:
    return datetime.now(timezone.utc)


class FailoverPlan(Base):
    __tablename__ = "dr_failover_plans"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    # draft | ready | executing | completed | failed
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")

    # Workload selection
    tag_filters: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    workload_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    is_dynamic: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    # Resolved plan (set during wizard approval)
    resolved_workloads: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # [{entity_id, entity_name, entity_type, source_adapter_id, external_id,
    #   recovery_point: {id, timestamp, source, consistency, delta_seconds},
    #   dependencies: [entity_id], stage: int, warnings: [str], status: str}]

    stages: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # [{stage: int, name: str, steps: [{type, name, entity_id, params, max_retries}]}]

    pre_scripts: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    post_scripts: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    desired_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estimated_duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_executed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    executions: Mapped[list["PlanExecution"]] = relationship(
        "PlanExecution", back_populates="plan", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_dr_plans_status", "status"),
        Index("ix_dr_plans_created_at", "created_at"),
    )


class PlanExecution(Base):
    __tablename__ = "dr_plan_executions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("dr_failover_plans.id", ondelete="CASCADE"), nullable=False
    )

    # pending | running | completed | failed | rolled_back | cancelled | dry_run_complete
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    is_dry_run: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    desired_timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    current_stage: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_stages: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    progress_pct: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    step_results: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    # [{step_index, stage, name, type, entity_id, status, result, error, started_at, completed_at, log: [str]}]

    initiated_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)

    plan: Mapped["FailoverPlan"] = relationship("FailoverPlan", back_populates="executions")

    __table_args__ = (
        Index("ix_dr_executions_plan", "plan_id"),
        Index("ix_dr_executions_status", "status"),
    )


class SavedFilter(Base):
    """
    Reusable workload selection filter.

    Filter rule shape (JSONB):
    {
      "include_tags": ["env=prod", "tier=db"],
      "exclude_tags": ["maintenance"],
      "match_mode": "all" | "any",
      "entity_types": ["virtual_machine", "volume", "replication_job"],
      "adapter_ids": ["uuid", ...]
    }
    """
    __tablename__ = "dr_saved_filters"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    rule: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    created_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_now, onupdate=_now)

    __table_args__ = (
        Index("ix_dr_filters_name", "name"),
    )
