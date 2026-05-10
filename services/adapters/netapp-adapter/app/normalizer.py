"""Convert ONTAP REST API objects to canonical Zenith entities."""
from __future__ import annotations

import uuid

from zenith_adapter_sdk.schemas.base import BaseEntity, EntityType, EntityStatus


def _vol_status(state: str | None) -> EntityStatus:
    return EntityStatus.ACTIVE if state == "online" else EntityStatus.INACTIVE if state == "offline" else EntityStatus.UNKNOWN


def normalize_volume(vol: dict, adapter_id: uuid.UUID) -> BaseEntity:
    vol_uuid = vol.get("uuid", "")
    space = vol.get("space", {})
    capacity_bytes = space.get("size", 0)
    used_bytes = space.get("used", 0)

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"netapp:{adapter_id}:volume:{vol_uuid}"),
        type=EntityType.VOLUME,
        external_id=vol_uuid,
        source_adapter_id=adapter_id,
        name=vol.get("name", vol_uuid),
        status=_vol_status(vol.get("state")),
        metadata={
            "size_gb": round(capacity_bytes / (1024 ** 3), 2),
            "used_gb": round(used_bytes / (1024 ** 3), 2),
            "style": vol.get("style", ""),
            "svm": vol.get("svm", {}).get("name", ""),
            "state": vol.get("state", ""),
            "protocol": _infer_protocol(vol),
        },
        tags=["netapp", "ontap"],
    )


def normalize_lun(lun: dict, adapter_id: uuid.UUID) -> BaseEntity:
    lun_uuid = lun.get("uuid", "")
    space = lun.get("space", {})
    size_bytes = space.get("size", 0)

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"netapp:{adapter_id}:lun:{lun_uuid}"),
        type=EntityType.LUN,
        external_id=lun_uuid,
        source_adapter_id=adapter_id,
        name=lun.get("name", lun_uuid),
        status=EntityStatus.ACTIVE if lun.get("enabled", True) else EntityStatus.INACTIVE,
        metadata={
            "size_gb": round(size_bytes / (1024 ** 3), 2),
            "svm": lun.get("svm", {}).get("name", ""),
            "volume": lun.get("location", {}).get("volume", {}).get("name", ""),
            "serial": lun.get("serial_number", ""),
        },
        tags=["netapp", "ontap", "lun"],
    )


def normalize_aggregate(agg: dict, adapter_id: uuid.UUID) -> BaseEntity:
    agg_uuid = agg.get("uuid", "")
    space = agg.get("space", {}).get("block_storage", {})
    total = space.get("size", 0)
    used = space.get("used", 0)

    return BaseEntity(
        id=uuid.uuid5(uuid.NAMESPACE_DNS, f"netapp:{adapter_id}:aggregate:{agg_uuid}"),
        type=EntityType.STORAGE_ARRAY,
        external_id=agg_uuid,
        source_adapter_id=adapter_id,
        name=agg.get("name", agg_uuid),
        status=EntityStatus.ACTIVE if agg.get("state") == "online" else EntityStatus.ERROR,
        metadata={
            "capacity_gb": round(total / (1024 ** 3), 2),
            "used_gb": round(used / (1024 ** 3), 2),
            "node": agg.get("node", {}).get("name", ""),
            "state": agg.get("state", ""),
        },
        tags=["netapp", "ontap", "aggregate"],
    )


def _infer_protocol(vol: dict) -> str:
    nas = vol.get("nas")
    if nas:
        return "NFS" if nas.get("path") else "CIFS"
    return "iSCSI/FC"
