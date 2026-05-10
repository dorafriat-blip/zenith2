"""SQLAlchemy models used by auth-service (shared subset of core models)."""
from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Integer, String
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    ad_username: Mapped[str] = mapped_column(String(256), nullable=False, unique=True)
    ad_dn: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(256), nullable=True)
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ADConfig(Base):
    """Stores Active Directory connection config in DB (overrides env vars)."""
    __tablename__ = "ad_config"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)  # singleton row
    server: Mapped[str] = mapped_column(String(512), nullable=False)
    base_dn: Mapped[str] = mapped_column(String(512), nullable=False)
    bind_user: Mapped[str] = mapped_column(String(512), nullable=False)
    bind_password_enc: Mapped[str] = mapped_column(String(2048), nullable=False)  # base64 encoded, not plaintext
    user_search_base: Mapped[str | None] = mapped_column(String(512), nullable=True)
    group_search_base: Mapped[str | None] = mapped_column(String(512), nullable=True)
    use_tls: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class RBACPolicy(Base):
    __tablename__ = "rbac_policies"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    principal_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    principal_type: Mapped[str] = mapped_column(String(32), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actions: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False, default="global")
    scope_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)
    conditions: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
