"""
Adapter container lifecycle management.
Start / stop / restart / remove containers via Docker SDK.
"""
from __future__ import annotations

import os
import structlog

logger = structlog.get_logger()

_TYPE_IMAGE = {
    "vmware":     "zenith/adapter-vmware",
    "kubernetes": "zenith/adapter-kubernetes",
    "netapp":     "zenith/adapter-netapp",
    "network":    "zenith/adapter-network",
    "veeam":      "zenith/adapter-veeam",
    "k10":        "zenith/adapter-k10",
    "commvault":  "zenith/adapter-commvault",
}

_TYPE_PORT = {
    "vmware": 8081, "kubernetes": 8082, "netapp": 8083,
    "network": 8084, "veeam": 8085, "k10": 8086, "commvault": 8087,
}

_TYPE_METRICS_PORT = {
    "vmware": 9091, "kubernetes": 9092, "netapp": 9093,
    "network": 9094, "veeam": 9095, "k10": 9096, "commvault": 9097,
}

_TYPE_CRED_ENVS = {
    "vmware":     {"host": "VCENTER_HOST", "username": "VCENTER_USERNAME", "password": "VCENTER_PASSWORD", "port": "VCENTER_PORT"},
    "kubernetes": {"api_server": "K8S_API_SERVER", "token": "K8S_TOKEN", "kubeconfig": "KUBECONFIG_B64"},
    "netapp":     {"host": "ONTAP_HOST", "username": "ONTAP_USERNAME", "password": "ONTAP_PASSWORD"},
    "network":    {"devices": "NETWORK_DEVICES_JSON"},
    "veeam":      {"host": "VEEAM_HOST", "port": "VEEAM_PORT", "username": "VEEAM_USERNAME", "password": "VEEAM_PASSWORD"},
    "k10":        {"endpoint": "K10_ENDPOINT", "token": "K10_TOKEN"},
    "commvault":  {"host": "COMMVAULT_HOST", "username": "COMMVAULT_USERNAME", "password": "COMMVAULT_PASSWORD"},
}

# Per-type env var name for api_version (consumed by each adapter as needed)
_TYPE_VERSION_ENV = {
    "vmware":     "VCENTER_API_VERSION",
    "kubernetes": "K8S_API_VERSION",
    "netapp":     "ONTAP_API_VERSION",
    "network":    "NETWORK_API_VERSION",
    "veeam":      "VEEAM_API_VERSION",
    "k10":        "K10_API_VERSION",
    "commvault":  "COMMVAULT_API_VERSION",
}

VERSION = os.environ.get("ZENITH_VERSION", "0.1.0")
NETWORK = os.environ.get("ZENITH_NETWORK", "project-zenith2_zenith-internal")
NATS_URL = os.environ.get("NATS_URL_FOR_ADAPTERS", "nats://nats:4222")
NATS_PASSWORD = os.environ.get("NATS_PASSWORD", "")
CORE_SERVICE_URL = "http://core-service:8001"
VAULT_SERVICE_URL = "http://vault-service:8003"


async def launch_adapter_container(
    adapter_id: str,
    adapter_type: str,
    container_name: str,
    credentials: dict,
    config_secret_ref: str | None,
) -> str | None:
    """
    Start the adapter container. Returns container id or None on failure.
    Credentials dict keys match _TYPE_CRED_ENVS mapping.
    """
    import docker  # imported lazily — not available in unit tests without socket

    image_base = _TYPE_IMAGE.get(adapter_type)
    if not image_base:
        logger.warning("container_launcher.unknown_type", adapter_type=adapter_type)
        return None

    image = f"{image_base}:{VERSION}"
    port = _TYPE_PORT.get(adapter_type, 8080)
    metrics_port = _TYPE_METRICS_PORT.get(adapter_type, 9090)

    env = {
        "ADAPTER_ID": adapter_id,
        "NATS_URL": NATS_URL,
        "CORE_SERVICE_URL": CORE_SERVICE_URL,
        "VAULT_SERVICE_URL": VAULT_SERVICE_URL,
        "PORT": str(port),
        "METRICS_PORT": str(metrics_port),
        "MOCK_MODE": "false",
    }
    if NATS_PASSWORD:
        env["NATS_PASSWORD"] = NATS_PASSWORD

    # Map credential dict keys → adapter env var names
    cred_map = _TYPE_CRED_ENVS.get(adapter_type, {})
    for cred_key, env_var in cred_map.items():
        if cred_key in credentials:
            env[env_var] = str(credentials[cred_key])

    # Forward api_version when supplied (UI wizard catalog selection)
    version = credentials.get("api_version")
    if version:
        version_env = _TYPE_VERSION_ENV.get(adapter_type)
        if version_env:
            env[version_env] = str(version)

    # Adapter-specific secret ref env var names
    _SECRET_REF_ENVS = {
        "vmware":     "VCENTER_SECRET_REF",
        "netapp":     "ONTAP_SECRET_REF",
        "kubernetes": "K8S_SECRET_REF",
        "network":    "NETWORK_SECRET_REF",
        "veeam":      "VEEAM_SECRET_REF",
        "k10":        "K10_SECRET_REF",
        "commvault":  "COMMVAULT_SECRET_REF",
    }
    if config_secret_ref:
        ref_env = _SECRET_REF_ENVS.get(adapter_type, f"{adapter_type.upper()}_SECRET_REF")
        env[ref_env] = config_secret_ref

    try:
        docker_client = docker.from_env()
        # Remove any stale container with the same name
        try:
            old = docker_client.containers.get(container_name)
            old.remove(force=True)
            logger.info("container_launcher.removed_stale", name=container_name)
        except docker.errors.NotFound:
            pass

        container = docker_client.containers.run(
            image,
            name=container_name,
            detach=True,
            network=NETWORK,
            environment=env,
            restart_policy={"Name": "unless-stopped"},
        )
        logger.info("container_launcher.started", name=container_name, id=container.short_id, image=image)
        return container.id
    except docker.errors.ImageNotFound:
        logger.warning("container_launcher.image_not_found", image=image)
        return None
    except Exception as exc:
        logger.exception("container_launcher.failed", name=container_name, error=str(exc))
        return None


def _get_container(container_name: str):
    import docker
    try:
        return docker.from_env().containers.get(container_name)
    except Exception:
        return None


def container_status(container_name: str) -> str:
    """Return Docker container status string or 'not_found'."""
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        return c.status  # running / exited / paused / restarting / created
    except docker.errors.NotFound:
        return "not_found"
    except Exception:
        return "unknown"


def stop_container(container_name: str) -> bool:
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        c.stop(timeout=10)
        logger.info("container_launcher.stopped", name=container_name)
        return True
    except docker.errors.NotFound:
        return False
    except Exception as exc:
        logger.exception("container_launcher.stop_failed", name=container_name, error=str(exc))
        return False


def restart_container(container_name: str) -> bool:
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        c.restart(timeout=10)
        logger.info("container_launcher.restarted", name=container_name)
        return True
    except docker.errors.NotFound:
        return False
    except Exception as exc:
        logger.exception("container_launcher.restart_failed", name=container_name, error=str(exc))
        return False


def start_stopped_container(container_name: str) -> bool:
    """Start a container that exists but is stopped/exited."""
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        c.start()
        logger.info("container_launcher.start_existing", name=container_name)
        return True
    except docker.errors.NotFound:
        return False
    except Exception as exc:
        logger.exception("container_launcher.start_failed", name=container_name, error=str(exc))
        return False


def container_logs(container_name: str, tail: int = 150) -> str:
    """Return last N log lines from the container, or error message."""
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        raw = c.logs(tail=tail, timestamps=True)
        return raw.decode("utf-8", errors="replace")
    except docker.errors.NotFound:
        return f"Container '{container_name}' not found."
    except Exception as exc:
        return f"Failed to fetch logs: {exc}"


def remove_container(container_name: str) -> bool:
    """Stop and remove container."""
    import docker
    try:
        c = docker.from_env().containers.get(container_name)
        c.remove(force=True)
        logger.info("container_launcher.removed", name=container_name)
        return True
    except docker.errors.NotFound:
        return True  # already gone
    except Exception as exc:
        logger.exception("container_launcher.remove_failed", name=container_name, error=str(exc))
        return False
