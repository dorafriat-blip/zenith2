"""
pyVmomi vCenter connection pool.
Circuit breaker wraps all vCenter API calls.
"""
from __future__ import annotations

import ssl
from typing import Any

import structlog
from pyVim.connect import SmartConnect, Disconnect
from pyVmomi import vim

logger = structlog.get_logger()


class VCenterClient:
    def __init__(self, host: str, port: int, username: str, password: str, verify_ssl: bool = False) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._verify_ssl = verify_ssl
        self._si: Any = None  # ServiceInstance

    def connect(self) -> None:
        ctx = None if self._verify_ssl else ssl._create_unverified_context()
        self._si = SmartConnect(
            host=self._host,
            port=self._port,
            user=self._username,
            pwd=self._password,
            sslContext=ctx,
        )
        logger.info("vcenter.connected", host=self._host)

    def disconnect(self) -> None:
        if self._si:
            Disconnect(self._si)
            self._si = None

    def get_content(self):
        if not self._si:
            raise RuntimeError("Not connected to vCenter")
        return self._si.RetrieveContent()

    def get_all_vms(self) -> list[vim.VirtualMachine]:
        content = self.get_content()
        container = content.viewManager.CreateContainerView(
            content.rootFolder, [vim.VirtualMachine], True
        )
        vms = list(container.view)
        container.Destroy()
        return vms

    def get_all_hosts(self) -> list[vim.HostSystem]:
        content = self.get_content()
        container = content.viewManager.CreateContainerView(
            content.rootFolder, [vim.HostSystem], True
        )
        hosts = list(container.view)
        container.Destroy()
        return hosts

    def get_all_datastores(self) -> list[vim.Datastore]:
        content = self.get_content()
        container = content.viewManager.CreateContainerView(
            content.rootFolder, [vim.Datastore], True
        )
        ds = list(container.view)
        container.Destroy()
        return ds

    def power_on_vm(self, vm_moref: str) -> None:
        vm = self._get_vm_by_moref(vm_moref)
        task = vm.PowerOnVM_Task()
        self._wait_for_task(task)

    def power_off_vm(self, vm_moref: str) -> None:
        vm = self._get_vm_by_moref(vm_moref)
        task = vm.PowerOffVM_Task()
        self._wait_for_task(task)

    def reboot_vm(self, vm_moref: str) -> None:
        vm = self._get_vm_by_moref(vm_moref)
        vm.RebootGuest()

    def create_snapshot(self, vm_moref: str, name: str, description: str = "") -> None:
        vm = self._get_vm_by_moref(vm_moref)
        task = vm.CreateSnapshot_Task(
            name=name, description=description, memory=False, quiesce=True
        )
        self._wait_for_task(task)

    def _get_vm_by_moref(self, moref: str) -> vim.VirtualMachine:
        content = self.get_content()
        return content.searchIndex.FindByUuid(None, moref, True, True) or \
               vim.VirtualMachine(moref)

    def _wait_for_task(self, task, timeout: int = 120) -> None:
        import time
        deadline = time.time() + timeout
        while time.time() < deadline:
            if task.info.state == vim.TaskInfo.State.success:
                return
            if task.info.state == vim.TaskInfo.State.error:
                raise RuntimeError(f"vCenter task failed: {task.info.error}")
            time.sleep(1)
        raise TimeoutError("vCenter task timed out")
