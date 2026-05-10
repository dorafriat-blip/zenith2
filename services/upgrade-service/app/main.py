from __future__ import annotations

import asyncio
import hashlib
import json
import os
import subprocess
import tarfile
import tempfile
from contextlib import asynccontextmanager
from enum import Enum
from pathlib import Path

import structlog
from fastapi import FastAPI, HTTPException, UploadFile, File, BackgroundTasks
from pydantic import BaseModel

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import load_pem_public_key

logger = structlog.get_logger()

BUNDLE_DIR = Path(os.environ.get("BUNDLE_DIR", "/bundles"))
PUBLIC_KEY_PATH = os.environ.get("BUNDLE_SIGNING_PUBLIC_KEY", "/certs/bundle-signing.pub")

BUNDLE_DIR.mkdir(parents=True, exist_ok=True)


class UpgradeState(str, Enum):
    IDLE = "idle"
    UPLOADING = "uploading"
    VERIFYING = "verifying"
    LOADING = "loading"
    MIGRATING = "migrating"
    APPLYING = "applying"
    DONE = "done"
    FAILED = "failed"


_state = UpgradeState.IDLE
_error: str | None = None
_progress: str = ""


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("upgrade_service.startup")
    yield


app = FastAPI(title="Zenith Upgrade Service", lifespan=lifespan, docs_url=None)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "service": "upgrade-service"}


@app.get("/api/v1/upgrade/status")
async def upgrade_status() -> dict:
    return {"state": _state, "progress": _progress, "error": _error}


@app.post("/api/v1/upgrade/upload")
async def upload_bundle(background_tasks: BackgroundTasks, bundle: UploadFile = File(...)) -> dict:
    global _state, _error, _progress
    if _state not in (UpgradeState.IDLE, UpgradeState.DONE, UpgradeState.FAILED):
        raise HTTPException(409, f"Upgrade already in progress: {_state}")

    _state = UpgradeState.UPLOADING
    _error = None
    bundle_path = BUNDLE_DIR / bundle.filename
    sig_path = BUNDLE_DIR / (bundle.filename + ".sig")

    with open(bundle_path, "wb") as f:
        content = await bundle.read()
        f.write(content)

    logger.info("upgrade.uploaded", filename=bundle.filename, size=len(content))
    return {"filename": bundle.filename, "size": len(content), "state": _state}


@app.post("/api/v1/upgrade/upload-sig")
async def upload_sig(sig: UploadFile = File(...)) -> dict:
    sig_path = BUNDLE_DIR / sig.filename
    with open(sig_path, "wb") as f:
        f.write(await sig.read())
    return {"filename": sig.filename}


@app.post("/api/v1/upgrade/apply")
async def apply_bundle(background_tasks: BackgroundTasks, filename: str) -> dict:
    global _state
    if _state == UpgradeState.UPLOADING:
        _state = UpgradeState.VERIFYING
    bundle_path = BUNDLE_DIR / filename
    sig_path = BUNDLE_DIR / (filename + ".sig")

    if not bundle_path.exists():
        raise HTTPException(404, "Bundle not found")

    background_tasks.add_task(_run_upgrade, bundle_path, sig_path)
    return {"state": _state, "message": "Upgrade started"}


async def _run_upgrade(bundle_path: Path, sig_path: Path) -> None:
    global _state, _error, _progress

    try:
        _state = UpgradeState.VERIFYING
        _progress = "Verifying signature..."
        _verify_signature(bundle_path, sig_path)

        _state = UpgradeState.LOADING
        _progress = "Loading Docker images..."
        await _docker_load(bundle_path)

        _state = UpgradeState.MIGRATING
        _progress = "Running database migrations..."
        await _run_migrations()

        _state = UpgradeState.APPLYING
        _progress = "Restarting services..."
        await _restart_services()

        _state = UpgradeState.DONE
        _progress = "Upgrade complete."
        logger.info("upgrade.done")

    except Exception as exc:
        _state = UpgradeState.FAILED
        _error = str(exc)
        _progress = f"Failed: {exc}"
        logger.error("upgrade.failed", error=str(exc))


def _verify_signature(bundle_path: Path, sig_path: Path) -> None:
    if not sig_path.exists():
        raise ValueError("Signature file missing — bundle rejected")

    with open(PUBLIC_KEY_PATH, "rb") as f:
        pub_key = load_pem_public_key(f.read())

    if not isinstance(pub_key, Ed25519PublicKey):
        raise ValueError("Invalid public key type")

    bundle_hash = hashlib.sha256(bundle_path.read_bytes()).hexdigest().encode()
    sig = sig_path.read_bytes()

    pub_key.verify(sig, bundle_hash)
    logger.info("upgrade.signature_valid", bundle=bundle_path.name)


async def _docker_load(bundle_path: Path) -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        with tarfile.open(bundle_path, "r") as tar:
            tar.extractall(tmpdir)
        images_tar = Path(tmpdir) / "images.tar"
        if not images_tar.exists():
            raise ValueError("Bundle missing images.tar")
        proc = await asyncio.create_subprocess_exec(
            "docker", "load", "-i", str(images_tar),
            stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        if proc.returncode != 0:
            raise RuntimeError(f"docker load failed: {stderr.decode()}")
        logger.info("upgrade.images_loaded", output=stdout.decode()[:200])


async def _run_migrations() -> None:
    proc = await asyncio.create_subprocess_exec(
        "docker", "compose", "run", "--rm", "core-service", "alembic", "upgrade", "head",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate()
    if proc.returncode != 0:
        raise RuntimeError(f"Migration failed: {stderr.decode()}")


async def _restart_services() -> None:
    proc = await asyncio.create_subprocess_exec(
        "docker", "compose", "up", "-d", "--remove-orphans",
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()
