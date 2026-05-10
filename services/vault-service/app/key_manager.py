"""
Master key derivation from host-mounted key file.
Key file contains 32 random bytes (generated on first boot, stored on host FS).
Never stored in the DB or passed to containers directly.
"""
from __future__ import annotations

import os
import struct

import structlog

logger = structlog.get_logger()

_key: bytes | None = None


def load_master_key() -> bytes:
    global _key
    if _key is not None:
        return _key

    path = os.environ.get("MASTER_KEY_PATH", "/vault-keys/master.key")

    if not os.path.exists(path):
        logger.warning("vault.key_not_found", path=path, action="generating")
        _key = os.urandom(32)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(_key)
        logger.info("vault.key_generated", path=path)
    else:
        with open(path, "rb") as f:
            _key = f.read()
        if len(_key) != 32:
            raise ValueError(f"Master key must be 32 bytes, got {len(_key)}")
        logger.info("vault.key_loaded", path=path)

    return _key
