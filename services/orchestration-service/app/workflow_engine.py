"""
Workflow DAG execution engine.
Steps: run-script | call-api | wait-condition | send-notification
Each step retries independently with exponential backoff.
Scripts run in isolated Docker containers (no direct system access).
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()

DOCKER_SOCKET = "/var/run/docker.sock"
SCRIPT_IMAGE = "python:3.12-slim"


async def execute_workflow(workflow: dict, execution_id: str, vault_url: str) -> dict:
    steps = workflow.get("steps", [])
    results = []
    status = "completed"

    for i, step in enumerate(steps):
        logger.info("workflow.step_start", execution=execution_id, step=i, type=step.get("type"))
        try:
            result = await _execute_step(step, vault_url)
            results.append({"step": i, "status": "completed", "result": result})
        except Exception as exc:
            logger.error("workflow.step_failed", execution=execution_id, step=i, error=str(exc))
            results.append({"step": i, "status": "failed", "error": str(exc)})
            if not step.get("continue_on_failure", False):
                status = "failed"
                break

    return {"status": status, "results": results}


async def _execute_step(step: dict, vault_url: str) -> Any:
    step_type = step.get("type")
    retries = step.get("retries", 0)
    retry_delay = step.get("retry_delay_seconds", 5)

    for attempt in range(retries + 1):
        try:
            if step_type == "run-script":
                return await _run_script(step, vault_url)
            elif step_type == "call-api":
                return await _call_api(step)
            elif step_type == "wait-condition":
                return await _wait_condition(step)
            elif step_type == "send-notification":
                return await _send_notification(step)
            else:
                raise ValueError(f"Unknown step type: {step_type}")
        except Exception as exc:
            if attempt < retries:
                await asyncio.sleep(retry_delay * (2 ** attempt))
                continue
            raise


async def _run_script(step: dict, vault_url: str) -> dict:
    """Run script in isolated Docker container via Docker API over Unix socket."""
    script = step.get("script", "")
    language = step.get("language", "python")
    env_secret_refs = step.get("secret_refs", {})

    # Resolve secrets from vault
    env = {}
    for env_key, secret_ref in env_secret_refs.items():
        try:
            async with httpx.AsyncClient(base_url=vault_url, timeout=5.0) as client:
                resp = await client.get(f"/secrets/{secret_ref}/value")
                if resp.status_code == 200:
                    env[env_key] = resp.json()["value"]
        except Exception as exc:
            logger.warning("workflow.secret_resolve_failed", ref=secret_ref, error=str(exc))

    # Use Docker HTTP API over Unix socket
    transport = httpx.AsyncHTTPTransport(uds=DOCKER_SOCKET)
    async with httpx.AsyncClient(base_url="http://docker", transport=transport, timeout=300.0) as client:
        # Create container
        image = "python:3.12-slim" if language == "python" else "mcr.microsoft.com/powershell:latest"
        cmd = ["python3", "-c", script] if language == "python" else ["pwsh", "-Command", script]

        container_resp = await client.post("/v1.44/containers/create", json={
            "Image": image,
            "Cmd": cmd,
            "Env": [f"{k}={v}" for k, v in env.items()],
            "NetworkDisabled": True,
            "HostConfig": {"AutoRemove": True, "Memory": 256 * 1024 * 1024},
        })
        container_resp.raise_for_status()
        container_id = container_resp.json()["Id"]

        # Start container
        await client.post(f"/v1.44/containers/{container_id}/start")

        # Wait for completion
        wait_resp = await client.post(f"/v1.44/containers/{container_id}/wait")
        exit_code = wait_resp.json().get("StatusCode", -1)

        # Get logs
        logs_resp = await client.get(f"/v1.44/containers/{container_id}/logs",
                                      params={"stdout": True, "stderr": True})
        output = logs_resp.text[:10000]  # limit output size

    if exit_code != 0:
        raise RuntimeError(f"Script exited with code {exit_code}: {output}")

    return {"exit_code": exit_code, "output": output}


async def _call_api(step: dict) -> dict:
    url = step["url"]
    method = step.get("method", "GET").upper()
    body = step.get("body")
    headers = step.get("headers", {})

    async with httpx.AsyncClient(timeout=30.0) as client:
        resp = await client.request(method, url, json=body, headers=headers)
        resp.raise_for_status()
        return {"status_code": resp.status_code, "body": resp.text[:5000]}


async def _wait_condition(step: dict) -> dict:
    condition = step.get("condition", "")
    timeout = step.get("timeout_seconds", 60)
    poll_interval = step.get("poll_interval_seconds", 5)

    deadline = asyncio.get_event_loop().time() + timeout
    while asyncio.get_event_loop().time() < deadline:
        # Simple URL health check condition
        if condition.startswith("http"):
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    resp = await client.get(condition)
                    if resp.status_code < 400:
                        return {"condition_met": True}
            except Exception:
                pass
        await asyncio.sleep(poll_interval)

    raise TimeoutError(f"Condition not met within {timeout}s: {condition}")


async def _send_notification(step: dict) -> dict:
    logger.info("workflow.notification", message=step.get("message", ""))
    return {"notified": True}
