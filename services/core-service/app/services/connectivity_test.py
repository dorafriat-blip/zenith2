"""
Connectivity tests for each adapter type.
Uses httpx for HTTP-based checks; socket for raw TCP fallback.
No adapter-specific SDKs required — core-service stays lean.
"""
from __future__ import annotations

import asyncio
import socket
import ssl
from dataclasses import dataclass

import httpx
import structlog

logger = structlog.get_logger()


@dataclass
class TestResult:
    ok: bool
    message: str
    detail: str = ""


async def test_connection(adapter_type: str, credentials: dict) -> TestResult:
    try:
        fn = _TESTERS.get(adapter_type)
        if fn is None:
            return TestResult(ok=False, message=f"No connectivity test for type '{adapter_type}'")
        return await fn(credentials)
    except Exception as exc:
        return TestResult(ok=False, message="Unexpected error", detail=str(exc))


# ── VMware vCenter ─────────────────────────────────────────────────────────────

async def _test_vmware(creds: dict) -> TestResult:
    host = creds.get("host", "")
    port = int(creds.get("port", 443))
    username = creds.get("username", "")
    password = creds.get("password", "")

    if not host:
        return TestResult(ok=False, message="vCenter host is required")

    # Try SDK endpoint — returns 200 with WSDL even without auth
    url = f"https://{host}:{port}/sdk/vimService.wsdl"
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.get(url)
            if r.status_code not in (200, 401, 403):
                return TestResult(ok=False, message=f"vCenter unreachable (HTTP {r.status_code})", detail=url)
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {host}:{port}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))

    # Try REST session auth to validate credentials
    if username and password:
        session_url = f"https://{host}:{port}/rest/com/vmware/cis/session"
        try:
            async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
                r = await client.post(session_url, auth=(username, password))
                if r.status_code == 200:
                    return TestResult(ok=True, message=f"Connected to vCenter {host} — credentials valid")
                elif r.status_code in (401, 403):
                    return TestResult(ok=False, message="Authentication failed — check username/password")
                else:
                    # vSphere 7+ uses different auth path — host reachable is enough
                    return TestResult(ok=True, message=f"vCenter {host} reachable (auth endpoint returned {r.status_code})")
        except Exception:
            pass

    return TestResult(ok=True, message=f"vCenter {host}:{port} is reachable")


# ── NetApp ONTAP ───────────────────────────────────────────────────────────────

async def _test_netapp(creds: dict) -> TestResult:
    host = creds.get("host", "")
    username = creds.get("username", "admin")
    password = creds.get("password", "")

    if not host:
        return TestResult(ok=False, message="ONTAP host is required")

    url = f"https://{host}/api/cluster"
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.get(url, auth=(username, password))
            if r.status_code == 200:
                data = r.json()
                name = data.get("name", host)
                version = data.get("version", {}).get("full", "")
                return TestResult(ok=True, message=f"Connected to ONTAP cluster '{name}'", detail=version)
            elif r.status_code in (401, 403):
                return TestResult(ok=False, message="Authentication failed — check username/password")
            else:
                return TestResult(ok=False, message=f"ONTAP returned HTTP {r.status_code}", detail=url)
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {host}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))


# ── Kubernetes ─────────────────────────────────────────────────────────────────

async def _test_kubernetes(creds: dict) -> TestResult:
    api_server = creds.get("api_server", "").rstrip("/")
    token = creds.get("token", "")

    if not api_server:
        return TestResult(ok=False, message="API server URL is required")

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.get(f"{api_server}/version", headers=headers)
            if r.status_code == 200:
                data = r.json()
                ver = f"{data.get('major','')}.{data.get('minor','')}"
                return TestResult(ok=True, message=f"Connected to Kubernetes v{ver}", detail=api_server)
            elif r.status_code in (401, 403):
                return TestResult(ok=False, message="Authentication failed — check token")
            else:
                return TestResult(ok=False, message=f"API server returned HTTP {r.status_code}")
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {api_server}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))


# ── Veeam ──────────────────────────────────────────────────────────────────────

async def _test_veeam(creds: dict) -> TestResult:
    host = creds.get("host", "")
    port = int(creds.get("port", 9419))
    username = creds.get("username", "")
    password = creds.get("password", "")
    api_version = creds.get("api_version", "1.3-rev1")  # VBR 13 default

    if not host:
        return TestResult(ok=False, message="Veeam server host is required")

    url = f"https://{host}:{port}/api/oauth2/token"
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.post(
                url,
                data={"grant_type": "password", "username": username, "password": password},
                headers={
                    "Content-Type": "application/x-www-form-urlencoded",
                    "x-api-version": api_version,
                    "Accept": "application/json",
                },
            )
            if r.status_code == 200:
                return TestResult(ok=True, message=f"Connected to Veeam at {host}:{port}")
            elif r.status_code in (400, 401, 403):
                return TestResult(ok=False, message="Authentication failed — check credentials", detail=r.text[:300])
            else:
                return TestResult(ok=False, message=f"Veeam returned HTTP {r.status_code}", detail=r.text[:300])
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {host}:{port}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))


# ── Kasten K10 ─────────────────────────────────────────────────────────────────

async def _test_k10(creds: dict) -> TestResult:
    endpoint = creds.get("endpoint", "").rstrip("/")
    token = creds.get("token", "")

    if not endpoint:
        return TestResult(ok=False, message="K10 API endpoint is required")

    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.get(f"{endpoint}/v0/apiresource", headers=headers)
            if r.status_code == 200:
                return TestResult(ok=True, message=f"Connected to Kasten K10 at {endpoint}")
            elif r.status_code in (401, 403):
                return TestResult(ok=False, message="Authentication failed — check token")
            else:
                return TestResult(ok=False, message=f"K10 returned HTTP {r.status_code}")
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {endpoint}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))


# ── Commvault ──────────────────────────────────────────────────────────────────

async def _test_commvault(creds: dict) -> TestResult:
    host = creds.get("host", "")
    username = creds.get("username", "")
    password = creds.get("password", "")

    if not host:
        return TestResult(ok=False, message="CommCell host is required")

    url = f"https://{host}/webconsole/api/Login"
    try:
        async with httpx.AsyncClient(verify=False, timeout=10.0) as client:
            r = await client.post(url, json={"username": username, "password": password},
                                  headers={"Accept": "application/json"})
            if r.status_code == 200:
                return TestResult(ok=True, message=f"Connected to Commvault CommCell at {host}")
            elif r.status_code in (401, 403):
                return TestResult(ok=False, message="Authentication failed — check credentials")
            else:
                return TestResult(ok=False, message=f"CommCell returned HTTP {r.status_code}")
    except httpx.ConnectError as e:
        return TestResult(ok=False, message=f"Cannot connect to {host}", detail=str(e))
    except Exception as e:
        return TestResult(ok=False, message="Connection failed", detail=str(e))


# ── Network devices — TCP check ────────────────────────────────────────────────

async def _test_network(creds: dict) -> TestResult:
    devices = creds.get("devices", [])
    if not devices:
        return TestResult(ok=False, message="Add at least one device")

    results = []
    for dev in devices[:3]:  # test first 3 only
        ip = dev.get("ip", "")
        if not ip:
            continue
        try:
            loop = asyncio.get_event_loop()
            await loop.run_in_executor(None, _tcp_check, ip, 22, 5)
            results.append(f"{ip}: reachable")
        except Exception as e:
            results.append(f"{ip}: unreachable ({e})")

    all_ok = all("reachable" in r for r in results)
    return TestResult(
        ok=all_ok,
        message="Network devices reachable" if all_ok else "Some devices unreachable",
        detail="; ".join(results),
    )


def _tcp_check(host: str, port: int, timeout: int) -> None:
    with socket.create_connection((host, port), timeout=timeout):
        pass


_TESTERS = {
    "vmware":     _test_vmware,
    "netapp":     _test_netapp,
    "kubernetes": _test_kubernetes,
    "veeam":      _test_veeam,
    "k10":        _test_k10,
    "commvault":  _test_commvault,
    "network":    _test_network,
}
