from __future__ import annotations

import os
import uuid
from contextlib import asynccontextmanager
from typing import Optional

import structlog
from fastapi import FastAPI, HTTPException, status, Depends
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from .jwt_manager import issue_token, verify_token
from .database import engine, SessionLocal
from .models import Base, RBACPolicy, User, ADConfig

logger = structlog.get_logger()

DEV_MODE = os.environ.get("DEV_MODE", "false").lower() == "true"
DEV_ADMIN_USERNAME = os.environ.get("DEV_ADMIN_USERNAME", "admin")
DEV_ADMIN_PASSWORD = os.environ.get("DEV_ADMIN_PASSWORD", "admin")

if not DEV_MODE:
    from .ad_client import ADClient
    _ad = ADClient()
else:
    _ad = None
    logger.warning("auth_service.dev_mode_active — AD bypassed, any credentials accepted")


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("auth_service.startup", dev_mode=DEV_MODE)
    yield
    await engine.dispose()
    logger.info("auth_service.shutdown")


async def get_db():
    async with SessionLocal() as db:
        yield db


app = FastAPI(title="Zenith Auth Service", lifespan=lifespan, docs_url=None)


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user_id: str
    username: str
    groups: list[str]


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "auth-service", "dev_mode": DEV_MODE}


@app.post("/auth/login", response_model=LoginResponse)
async def login(req: LoginRequest) -> LoginResponse:
    if DEV_MODE:
        # Accept configured admin creds OR any username with password "dev"
        valid = (
            (req.username == DEV_ADMIN_USERNAME and req.password == DEV_ADMIN_PASSWORD)
            or req.password == "dev"
        )
        if not valid:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                                detail=f"DEV MODE: use password '{DEV_ADMIN_PASSWORD}' or 'dev'")
        user_id = uuid.uuid5(uuid.NAMESPACE_DNS, f"dev:{req.username}")
        groups = ["Zenith-Admins"] if req.username == DEV_ADMIN_USERNAME else ["Zenith-Users"]
        is_admin = req.username == DEV_ADMIN_USERNAME
        token = issue_token(user_id, req.username, groups, is_admin)
        logger.info("auth.dev_login", username=req.username)
        return LoginResponse(
            access_token=token, expires_in=28800,
            user_id=str(user_id), username=req.username, groups=groups,
        )

    user = _ad.authenticate(req.username, req.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    user_id = uuid.uuid5(uuid.NAMESPACE_DN, user.dn)
    is_admin = "Zenith-Admins" in user.groups
    token = issue_token(user_id, user.username, user.groups, is_admin)
    logger.info("auth.login.success", username=user.username)
    return LoginResponse(
        access_token=token, expires_in=28800,
        user_id=str(user_id), username=user.username, groups=user.groups,
    )


@app.post("/auth/verify")
async def verify(token: str) -> dict:
    try:
        payload = verify_token(token)
        return {"valid": True, "payload": payload}
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc))


# ── RBAC Management ───────────────────────────────────────────────────────────

def _policy_to_dict(p: RBACPolicy) -> dict:
    return {
        "id": str(p.id),
        "principal_id": str(p.principal_id),
        "principal_type": p.principal_type,
        "resource_type": p.resource_type,
        "actions": p.actions,
        "scope_type": p.scope_type,
        "scope_id": str(p.scope_id) if p.scope_id else None,
        "conditions": p.conditions,
        "expires_at": p.expires_at.isoformat() if p.expires_at else None,
    }


class PolicyCreate(BaseModel):
    principal_id: str
    principal_type: str = "user"
    resource_type: str
    actions: list[str]
    scope_type: str = "global"
    scope_id: Optional[str] = None
    conditions: dict = {}
    expires_at: Optional[str] = None


@app.get("/auth/rbac/policies")
async def list_policies(db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(select(RBACPolicy).order_by(RBACPolicy.resource_type))
    return [_policy_to_dict(p) for p in result.scalars().all()]


@app.post("/auth/rbac/policies", status_code=201)
async def create_policy(body: PolicyCreate, db: AsyncSession = Depends(get_db)) -> dict:
    from datetime import datetime
    p = RBACPolicy(
        principal_id=uuid.UUID(body.principal_id),
        principal_type=body.principal_type,
        resource_type=body.resource_type,
        actions=body.actions,
        scope_type=body.scope_type,
        scope_id=uuid.UUID(body.scope_id) if body.scope_id else None,
        conditions=body.conditions,
        expires_at=datetime.fromisoformat(body.expires_at) if body.expires_at else None,
    )
    db.add(p)
    await db.commit()
    await db.refresh(p)
    return _policy_to_dict(p)


@app.delete("/auth/rbac/policies/{policy_id}", status_code=204)
async def delete_policy(policy_id: str, db: AsyncSession = Depends(get_db)) -> None:
    p = await db.get(RBACPolicy, uuid.UUID(policy_id))
    if p:
        await db.delete(p)
        await db.commit()


@app.get("/auth/rbac/users")
async def list_users(db: AsyncSession = Depends(get_db)) -> list[dict]:
    result = await db.execute(select(User).order_by(User.ad_username))
    return [
        {"id": str(u.id), "username": u.ad_username, "display_name": u.display_name,
         "email": u.email, "is_active": u.is_active,
         "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None}
        for u in result.scalars().all()
    ]


RESOURCE_TYPES = ["inventory", "adapters", "workflows", "backup", "terminal", "secrets", "rbac", "system"]
ACTIONS = ["read", "write", "execute", "ssh_connect", "backup_restore", "admin"]


@app.get("/auth/rbac/meta")
async def rbac_meta() -> dict:
    return {"resource_types": RESOURCE_TYPES, "actions": ACTIONS, "scope_types": ["global", "adapter", "cluster", "resource"]}


# ── Active Directory Configuration ────────────────────────────────────────────

import base64
from datetime import timezone


class ADConfigUpdate(BaseModel):
    server: str
    base_dn: str
    bind_user: str
    bind_password: str | None = None
    user_search_base: str | None = None
    group_search_base: str | None = None
    use_tls: bool = True


def _encode_pass(p: str) -> str:
    return base64.b64encode(p.encode()).decode()

def _decode_pass(enc: str) -> str:
    try: return base64.b64decode(enc.encode()).decode()
    except Exception: return ""


@app.get("/auth/config/ad")
async def get_ad_config(db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(ADConfig).where(ADConfig.id == 1))
    cfg = result.scalar_one_or_none()
    if not cfg:
        # Return env-var defaults (mask password)
        return {
            "configured": False,
            "server": os.environ.get("AD_SERVER", ""),
            "base_dn": os.environ.get("AD_BASE_DN", ""),
            "bind_user": os.environ.get("AD_BIND_USER", ""),
            "bind_password": "●●●●●●●●" if os.environ.get("AD_BIND_PASSWORD") else "",
            "user_search_base": os.environ.get("AD_USER_SEARCH_BASE", ""),
            "group_search_base": os.environ.get("AD_GROUP_SEARCH_BASE", ""),
            "use_tls": True,
            "dev_mode": DEV_MODE,
        }
    return {
        "configured": True,
        "server": cfg.server,
        "base_dn": cfg.base_dn,
        "bind_user": cfg.bind_user,
        "bind_password": "●●●●●●●●",
        "user_search_base": cfg.user_search_base or "",
        "group_search_base": cfg.group_search_base or "",
        "use_tls": cfg.use_tls,
        "dev_mode": DEV_MODE,
        "updated_at": cfg.updated_at.isoformat() if cfg.updated_at else None,
    }


@app.put("/auth/config/ad")
async def update_ad_config(body: ADConfigUpdate, db: AsyncSession = Depends(get_db)) -> dict:
    result = await db.execute(select(ADConfig).where(ADConfig.id == 1))
    cfg = result.scalar_one_or_none()

    if cfg is None:
        if not body.bind_password:
            raise HTTPException(400, "bind_password required for initial configuration")
        cfg = ADConfig(
            id=1,
            server=body.server,
            base_dn=body.base_dn,
            bind_user=body.bind_user,
            bind_password_enc=_encode_pass(body.bind_password),
            user_search_base=body.user_search_base,
            group_search_base=body.group_search_base,
            use_tls=body.use_tls,
            updated_at=__import__("datetime").datetime.now(timezone.utc),
        )
        db.add(cfg)
    else:
        cfg.server = body.server
        cfg.base_dn = body.base_dn
        cfg.bind_user = body.bind_user
        if body.bind_password:
            cfg.bind_password_enc = _encode_pass(body.bind_password)
        cfg.user_search_base = body.user_search_base
        cfg.group_search_base = body.group_search_base
        cfg.use_tls = body.use_tls
        cfg.updated_at = __import__("datetime").datetime.now(timezone.utc)

    await db.commit()
    logger.info("auth.ad_config_updated", server=body.server)
    return {"ok": True, "message": "AD configuration saved. Restart auth-service to apply changes."}


@app.post("/auth/config/ad/test")
async def test_ad_connection(body: ADConfigUpdate, db: AsyncSession = Depends(get_db)) -> dict:
    if DEV_MODE:
        return {"ok": True, "message": "DEV MODE — AD test bypassed"}
    try:
        from .ad_client import ADClient
        test_client = ADClient(
            server=body.server,
            base_dn=body.base_dn,
            bind_user=body.bind_user,
            bind_password=body.bind_password or "",
        )
        ok = test_client.test_connection()
        return {"ok": ok, "message": "Connection successful" if ok else "Connection failed"}
    except Exception as exc:
        return {"ok": False, "message": str(exc)}
