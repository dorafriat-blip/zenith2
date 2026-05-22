"""
NetApp ONTAP REST API client.
Polling-based (no event streaming by default).
Optional EMS event ingestion for state changes.
"""
from __future__ import annotations

import ssl
from typing import Any

import httpx
import structlog

logger = structlog.get_logger()


class ONTAPClient:
    def __init__(self, host: str, username: str, password: str, verify_ssl: bool = False) -> None:
        self._base = f"https://{host}/api"
        self._auth = (username, password)
        self._verify = verify_ssl
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=self._base,
            auth=self._auth,
            verify=self._verify,
            timeout=30.0,
            headers={"Accept": "application/json"},
        )
        # Test connectivity
        resp = await self._client.get("/cluster")
        resp.raise_for_status()
        info = resp.json()
        logger.info("ontap.connected", cluster=info.get("name"), version=info.get("version", {}).get("full"))

    async def disconnect(self) -> None:
        if self._client:
            await self._client.aclose()

    async def get_cluster_info(self) -> dict:
        resp = await self._client.get("/cluster")
        resp.raise_for_status()
        return resp.json()

    async def get_volumes(self) -> list[dict]:
        resp = await self._client.get("/storage/volumes?fields=name,uuid,state,svm,style,space&return_records=true&max_records=10000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_luns(self) -> list[dict]:
        resp = await self._client.get("/storage/luns?return_records=true&max_records=10000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_aggregates(self) -> list[dict]:
        resp = await self._client.get("/storage/aggregates?fields=name,uuid,state,space&return_records=true&max_records=1000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def expand_volume(self, volume_uuid: str, new_size_bytes: int) -> None:
        resp = await self._client.patch(f"/storage/volumes/{volume_uuid}", json={"space": {"size": new_size_bytes}})
        resp.raise_for_status()

    async def create_snapshot(self, volume_uuid: str, name: str) -> None:
        resp = await self._client.post(f"/storage/volumes/{volume_uuid}/snapshots", json={"name": name})
        resp.raise_for_status()

    async def restore_snapshot(self, volume_uuid: str, snapshot_uuid: str) -> None:
        resp = await self._client.patch(
            f"/storage/volumes/{volume_uuid}",
            json={"restore_to": {"snapshot": {"uuid": snapshot_uuid}}},
        )
        resp.raise_for_status()

    async def get_snapmirror_relationships(self) -> list[dict]:
        resp = await self._client.get("/snapmirror/relationships?fields=uuid,state,source,destination,healthy&return_records=true&max_records=1000")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def get_igroups(self, svm_name: str | None = None) -> list[dict]:
        params = "fields=uuid,name,svm&return_records=true&max_records=1000"
        if svm_name:
            params += f"&svm.name={svm_name}"
        resp = await self._client.get(f"/protocols/san/igroups?{params}")
        resp.raise_for_status()
        return resp.json().get("records", [])

    async def map_lun(self, lun_uuid: str, igroup_name: str, svm_name: str) -> None:
        body = {
            "lun": {"uuid": lun_uuid},
            "igroup": {"name": igroup_name, "svm": {"name": svm_name}},
        }
        resp = await self._client.post("/protocols/san/lun-maps", json=body)
        resp.raise_for_status()

    async def unmap_lun(self, lun_uuid: str, igroup_name: str, svm_name: str) -> None:
        # Find igroup UUID by name+svm
        igroups = await self.get_igroups(svm_name)
        igroup = next((ig for ig in igroups if ig.get("name") == igroup_name), None)
        if not igroup:
            raise ValueError(f"igroup {igroup_name!r} not found in SVM {svm_name!r}")
        igroup_uuid = igroup["uuid"]
        resp = await self._client.delete(f"/protocols/san/lun-maps/{igroup_uuid}/{lun_uuid}")
        resp.raise_for_status()

    async def get_perf_metrics(self, volume_uuid: str, duration: str = "PT5M") -> dict:
        resp = await self._client.get(
            f"/storage/volumes/{volume_uuid}/metrics",
            params={"duration": duration},
        )
        if resp.status_code != 200:
            return {}
        return resp.json()
