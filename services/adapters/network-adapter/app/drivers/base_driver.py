"""Abstract base for all network device drivers."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class DeviceConfig:
    hostname: str
    host: str
    port: int = 22
    username: str = ""
    password: str = ""
    device_type: str = ""   # NAPALM/Netmiko driver name
    timeout: int = 30


class BaseNetworkDriver(ABC):
    def __init__(self, config: DeviceConfig) -> None:
        self.config = config

    @abstractmethod
    def connect(self) -> None: ...

    @abstractmethod
    def disconnect(self) -> None: ...

    @abstractmethod
    def get_facts(self) -> dict: ...

    @abstractmethod
    def get_interfaces(self) -> dict: ...

    @abstractmethod
    def get_vlans(self) -> dict: ...

    @abstractmethod
    def get_lldp_neighbors(self) -> dict: ...

    @abstractmethod
    def send_config(self, config_lines: list[str]) -> str: ...
