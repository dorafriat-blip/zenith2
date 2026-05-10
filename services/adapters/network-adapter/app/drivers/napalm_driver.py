"""
NAPALM-based driver. Handles: cisco_ios, cisco_nxos, eos (arista), junos, ios (aruba via generic SSH).
"""
from __future__ import annotations

import napalm
import structlog

from .base_driver import BaseNetworkDriver, DeviceConfig

logger = structlog.get_logger()

NAPALM_DRIVER_MAP = {
    "cisco_ios": "ios",
    "cisco_nxos": "nxos_ssh",
    "arista": "eos",
    "juniper": "junos",
    "aruba": "ios",  # Aruba CX via generic IOS-like SSH
    "generic": "ios",
}


class NAPALMDriver(BaseNetworkDriver):
    def __init__(self, config: DeviceConfig) -> None:
        super().__init__(config)
        driver_name = NAPALM_DRIVER_MAP.get(config.device_type, "ios")
        driver_class = napalm.get_network_driver(driver_name)
        self._device = driver_class(
            hostname=config.host,
            username=config.username,
            password=config.password,
            optional_args={
                "port": config.port,
                "timeout": config.timeout,
            },
        )

    def connect(self) -> None:
        self._device.open()
        logger.info("napalm.connected", host=self.config.host, type=self.config.device_type)

    def disconnect(self) -> None:
        try:
            self._device.close()
        except Exception:
            pass

    def get_facts(self) -> dict:
        return self._device.get_facts()

    def get_interfaces(self) -> dict:
        ifaces = self._device.get_interfaces()
        try:
            ip_ifaces = self._device.get_interfaces_ip()
            for name, ip_data in ip_ifaces.items():
                if name in ifaces:
                    ifaces[name]["ip_addresses"] = ip_data.get("ipv4", {})
        except Exception:
            pass
        return ifaces

    def get_vlans(self) -> dict:
        try:
            return self._device.get_vlans()
        except NotImplementedError:
            return {}

    def get_lldp_neighbors(self) -> dict:
        try:
            return self._device.get_lldp_neighbors()
        except NotImplementedError:
            return {}

    def send_config(self, config_lines: list[str]) -> str:
        self._device.load_merge_candidate(config="\n".join(config_lines))
        diff = self._device.compare_config()
        self._device.commit_config()
        return diff
