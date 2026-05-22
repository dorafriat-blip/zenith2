"""Convert NAPALM facts/interfaces/VLANs to canonical Zenith entities."""
from __future__ import annotations

import uuid
from typing import Any

from zenith_adapter_sdk.schemas.base import BaseEntity, EntityType, EntityStatus


def normalize_device(facts: dict, host: str, device_type: str, adapter_id: uuid.UUID) -> BaseEntity:
    hostname = facts.get("hostname") or host
    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"network:{adapter_id}:device:{hostname}"),
        type=EntityType.NETWORK_DEVICE,
        external_id=f"device:{hostname}",
        source_adapter_id=adapter_id,
        name=hostname,
        status=EntityStatus.ACTIVE,
        metadata={
            "vendor": facts.get("vendor", ""),
            "model": facts.get("model", ""),
            "os_version": facts.get("os_version", ""),
            "serial_number": facts.get("serial_number", ""),
            "uptime": facts.get("uptime", 0),
            "platform": device_type,
            "mgmt_ip": host,
            "port_count": len(facts.get("interface_list", [])),
        },
        tags=["network", device_type],
    )


def normalize_interfaces(
    interfaces: dict, device_hostname: str, device_id: uuid.UUID, adapter_id: uuid.UUID,
    mgmt_ip: str = "",
) -> list[BaseEntity]:
    entities = []
    for iface_name, iface_data in interfaces.items():
        is_up = iface_data.get("is_up", False)
        is_enabled = iface_data.get("is_enabled", True)
        status = EntityStatus.ACTIVE if is_up else (EntityStatus.INACTIVE if is_enabled else EntityStatus.MAINTENANCE)

        ip_list = list(iface_data.get("ip_addresses", {}).keys()) if iface_data.get("ip_addresses") else []
        entity = BaseEntity(
            id=uuid.uuid5(uuid.NAMESPACE_DNS, f"network:{adapter_id}:port:{device_hostname}:{iface_name}"),
            type=EntityType.PORT,
            external_id=f"port:{device_hostname}:{iface_name}",
            source_adapter_id=adapter_id,
            name=f"{device_hostname}/{iface_name}",
            status=status,
            metadata={
                "interface_name": iface_name,
                "admin_status": "up" if is_enabled else "down",
                "oper_status": "up" if is_up else "down",
                "speed_mbps": int(iface_data.get("speed", 0)),
                "mac_address": iface_data.get("mac_address", ""),
                "description": iface_data.get("description", ""),
                "ip_addresses": ip_list,
                "mtu": iface_data.get("mtu", 0),
                "last_flapped": iface_data.get("last_flapped", -1),
                "device_id": str(device_id),
                "mgmt_ip": mgmt_ip,
            },
            tags=["network", "port"],
        )
        entities.append(entity)
    return entities


def normalize_vlans(
    vlans: dict, device_hostname: str, device_id: uuid.UUID, adapter_id: uuid.UUID
) -> list[BaseEntity]:
    entities = []
    for vlan_id, vlan_data in vlans.items():
        entity = BaseEntity(
            id=uuid.uuid5(uuid.NAMESPACE_DNS, f"network:{adapter_id}:vlan:{device_hostname}:{vlan_id}"),
            type=EntityType.VLAN,
            external_id=f"vlan:{device_hostname}:{vlan_id}",
            source_adapter_id=adapter_id,
            name=vlan_data.get("name", f"VLAN{vlan_id}"),
            status=EntityStatus.ACTIVE if vlan_data.get("is_enabled", True) else EntityStatus.INACTIVE,
            metadata={
                "vlan_id": int(vlan_id),
                "description": vlan_data.get("name", ""),
                "interfaces": vlan_data.get("interfaces", []),
                "device_id": str(device_id),
            },
            tags=["network", "vlan"],
        )
        entities.append(entity)
    return entities
