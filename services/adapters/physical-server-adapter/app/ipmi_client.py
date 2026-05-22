"""pyghmi-based IPMI client for physical server management."""
from __future__ import annotations

from typing import Any

import structlog

logger = structlog.get_logger()

# Overall health derived from sensor states
_SENSOR_SEVERITY = {"ok": 0, "warning": 1, "critical": 2, "failed": 3}


class IPMIClient:
    def __init__(self, host: str, username: str, password: str, port: int = 623) -> None:
        self._host = host
        self._username = username
        self._password = password
        self._port = port
        self._session: Any = None

    def connect(self) -> None:
        from pyghmi.ipmi import command as ipmi_command
        self._session = ipmi_command.Command(
            bmc=self._host,
            userid=self._username,
            password=self._password,
            port=self._port,
        )
        # Probe — raises if unreachable
        self._session.get_power()

    def disconnect(self) -> None:
        if self._session:
            try:
                self._session.ipmi_session.logout()
            except Exception:
                pass
            self._session = None

    def get_power_state(self) -> str:
        result = self._session.get_power()
        return result.get("powerstate", "unknown")

    def power_on(self) -> None:
        self._session.set_power("on", wait=True)

    def power_off(self) -> None:
        self._session.set_power("off", wait=True)

    def power_cycle(self) -> None:
        self._session.set_power("reset", wait=True)

    def get_health(self) -> dict:
        """Return aggregated health: status string + sensor summary."""
        try:
            health = self._session.get_health()
            # health = {"badreadings": [...], "health": <int>}
            bad = health.get("badreadings", [])
            worst = 0
            sensors: list[dict] = []
            for r in bad:
                sev = r.get("severity", 0)
                worst = max(worst, sev)
                sensors.append({
                    "name": r.get("name", ""),
                    "value": r.get("value", ""),
                    "units": r.get("units", ""),
                    "severity": r.get("severitytext", ""),
                })
            status = "ok" if worst == 0 else ("warning" if worst < 4 else "critical")
            return {"status": status, "bad_sensors": sensors, "health_int": worst}
        except Exception as exc:
            return {"status": "unknown", "bad_sensors": [], "error": str(exc)}

    def get_sensor_readings(self) -> list[dict]:
        """Return all sensor readings (temperature, fans, voltages, etc.)."""
        try:
            readings = self._session.get_sensor_data()
            out = []
            for r in readings:
                if r is None:
                    continue
                out.append({
                    "name": getattr(r, "name", ""),
                    "value": getattr(r, "value", None),
                    "units": getattr(r, "units", ""),
                    "health": getattr(r, "health", 0),
                    "type": getattr(r, "type", ""),
                })
            return out
        except Exception:
            return []

    def get_bmc_info(self) -> dict:
        try:
            info = self._session.get_bmc_info()
            return {
                "manufacturer": info.get("Manufacturer ID", ""),
                "firmware": info.get("Firmware Revision", ""),
                "ipmi_version": info.get("IPMI Version", ""),
            }
        except Exception:
            return {}
