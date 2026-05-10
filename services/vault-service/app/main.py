from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from typing import Any

import structlog
from fastapi import FastAPI, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import Column, LargeBinary, String, select
from sqlalchemy.orm import DeclarativeBase

from .crypto import encrypt, decrypt
from .key_manager import load_master_key

logger = structlog.get_logger()

import os
DATABASE_URL = os.environ["DATABASE_URL"]
engine = create_async_engine(DATABASE_URL)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class SecretRecord(Base):
    __tablename__ = "vault_secrets"
    id = Column(String(256), primary_key=True)
    name = Column(String(256), nullable=False, unique=True)
    ciphertext = Column(LargeBinary, nullable=False)
    created_by = Column(String(256), nullable=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_master_key()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("vault_service.startup")
    yield
    await engine.dispose()


app = FastAPI(title="Zenith Vault Service", lifespan=lifespan, docs_url=None)


class SecretCreate(BaseModel):
    name: str
    value: str
    created_by: str | None = None


class SecretRef(BaseModel):
    id: str
    name: str


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "vault-service"}


@app.post("/secrets", response_model=SecretRef, status_code=201)
async def create_secret(req: SecretCreate) -> SecretRef:
    key = load_master_key()
    ct = encrypt(req.value, key)
    secret_id = str(uuid.uuid4())

    async with SessionLocal() as db:
        record = SecretRecord(id=secret_id, name=req.name, ciphertext=ct, created_by=req.created_by)
        db.add(record)
        await db.commit()

    logger.info("vault.secret_created", name=req.name)
    return SecretRef(id=secret_id, name=req.name)


@app.get("/secrets/{name:path}/value")
async def get_secret_value(name: str) -> dict:
    key = load_master_key()
    async with SessionLocal() as db:
        result = await db.execute(select(SecretRecord).where(SecretRecord.name == name))
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail="Secret not found")
        value = decrypt(record.ciphertext, key)
    logger.info("vault.secret_accessed", name=name)
    return {"name": name, "value": value}


@app.get("/secrets")
async def list_secrets() -> list[SecretRef]:
    async with SessionLocal() as db:
        result = await db.execute(select(SecretRecord))
        records = result.scalars().all()
    return [SecretRef(id=r.id, name=r.name) for r in records]


@app.delete("/secrets/{name:path}", status_code=204)
async def delete_secret(name: str) -> None:
    async with SessionLocal() as db:
        result = await db.execute(select(SecretRecord).where(SecretRecord.name == name))
        record = result.scalar_one_or_none()
        if record:
            await db.delete(record)
            await db.commit()
    logger.info("vault.secret_deleted", name=name)
