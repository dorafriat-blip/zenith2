"""
pyVmomi vCenter connection pool.
Circuit breaker wraps all vCenter API calls.
pyVmomi SoapStubAdapter is NOT thread-safe — _lock serializes all API calls.
"""
from __future__ import annotations

import ssl
import threading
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
        self._lock = threading.Lock()  # pyVmomi stub is not thread-safe

    def connect(self) -> None:
        with self._lock:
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
        with self._lock:
            if self._si:
                Disconnect(self._si)
                self._si = None

    def get_content(self):
        with self._lock:
            if not self._si:
                raise RuntimeError("Not connected to vCenter")
            return self._si.RetrieveContent()

    def get_all_vms(self) -> list[vim.VirtualMachine]:
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [vim.VirtualMachine], True
            )
            vms = list(container.view)
            container.Destroy()
        return vms

    def get_all_hosts(self) -> list[vim.HostSystem]:
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [vim.HostSystem], True
            )
            hosts = list(container.view)
            container.Destroy()
        return hosts

    def get_all_datastores(self) -> list[vim.Datastore]:
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [vim.Datastore], True
            )
            ds = list(container.view)
            container.Destroy()
        return ds

    def get_all_templates(self) -> list[vim.VirtualMachine]:
        all_vms = self.get_all_vms()
        return [vm for vm in all_vms if vm.config and vm.config.template]

    def get_all_resource_pools(self) -> list[vim.ResourcePool]:
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [vim.ResourcePool], True
            )
            pools = list(container.view)
            container.Destroy()
        return pools

    def get_all_vm_folders(self) -> list[vim.Folder]:
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [vim.Folder], True
            )
            folders = [f for f in container.view if hasattr(f, "childType") and vim.VirtualMachine in f.childType]
            container.Destroy()
        return folders

    def _get_obj_by_moref(self, obj_type, moref_value: str):
        """Retrieve a managed object by type and moref value. Lock held for full operation."""
        with self._lock:
            content = self._si.RetrieveContent()
            container = content.viewManager.CreateContainerView(
                content.rootFolder, [obj_type], True
            )
            result = None
            for obj in container.view:
                if obj._moId == moref_value:
                    result = obj
                    break
            container.Destroy()
        return result

    def clone_from_template(
        self,
        template_moref: str,
        vm_name: str,
        datastore_moref: str | None = None,
        resource_pool_moref: str | None = None,
        folder_moref: str | None = None,
        power_on: bool = True,
    ) -> str:
        """Clone a VM from template. Returns new VM moref."""
        template_vm = self._ref(vim.VirtualMachine, template_moref)

        # Resolve destination folder
        if folder_moref:
            folder = self._ref(vim.Folder, folder_moref)
        else:
            content = self.get_content()
            folder = None
            for dc in content.rootFolder.childEntity:
                if hasattr(dc, 'vmFolder'):
                    folder = dc.vmFolder
                    break
            if not folder:
                raise RuntimeError("Could not resolve destination folder")

        # Build relocate spec — pool is required for template clones
        relocate_spec = vim.vm.RelocateSpec()
        if datastore_moref:
            relocate_spec.datastore = self._ref(vim.Datastore, datastore_moref)

        if resource_pool_moref:
            relocate_spec.pool = self._ref(vim.ResourcePool, resource_pool_moref)
        else:
            # Default: first available resource pool (required when cloning templates)
            pools = self.get_all_resource_pools()
            default_pool = next((p for p in pools if p.name == 'Resources'), None) or (pools[0] if pools else None)
            if default_pool:
                relocate_spec.pool = default_pool

        clone_spec = vim.vm.CloneSpec(
            location=relocate_spec,
            powerOn=power_on,
            template=False,
        )

        task = template_vm.CloneVM_Task(folder=folder, name=vm_name, spec=clone_spec)
        self._wait_for_task(task, timeout=600)

        if task.info.result:
            return getattr(task.info.result, '_moId', str(task.info.result))
        return ""

    def power_on_vm(self, vm_moref: str) -> None:
        vm = self._ref(vim.VirtualMachine, vm_moref)
        task = vm.PowerOnVM_Task()
        self._wait_for_task(task)

    def power_off_vm(self, vm_moref: str) -> None:
        vm = self._ref(vim.VirtualMachine, vm_moref)
        task = vm.PowerOffVM_Task()
        self._wait_for_task(task)

    def reboot_vm(self, vm_moref: str) -> None:
        vm = self._ref(vim.VirtualMachine, vm_moref)
        vm.RebootGuest()

    def create_snapshot(self, vm_moref: str, name: str, description: str = "") -> None:
        vm = self._ref(vim.VirtualMachine, vm_moref)
        task = vm.CreateSnapshot_Task(
            name=name, description=description, memory=False, quiesce=True
        )
        self._wait_for_task(task)

    def enter_maintenance_mode(self, host_moref: str, timeout: int = 300) -> None:
        host = self._ref(vim.HostSystem, host_moref)
        task = host.EnterMaintenanceMode_Task(
            timeout=timeout,
            evacuatePoweredOffVms=True,
            maintenanceSpec=vim.host.MaintenanceSpec(),
        )
        self._wait_for_task(task, timeout=timeout + 60)

    def exit_maintenance_mode(self, host_moref: str, timeout: int = 60) -> None:
        host = self._ref(vim.HostSystem, host_moref)
        task = host.ExitMaintenanceMode_Task(timeout=timeout)
        self._wait_for_task(task)

    def evacuate_host(self, host_moref: str, timeout: int = 600) -> None:
        """Evacuate all powered-on VMs via DRS by entering maintenance mode."""
        host = self._ref(vim.HostSystem, host_moref)
        spec = vim.host.MaintenanceSpec()
        task = host.EnterMaintenanceMode_Task(
            timeout=timeout,
            evacuatePoweredOffVms=True,
            maintenanceSpec=spec,
        )
        self._wait_for_task(task, timeout=timeout + 60)

    def resize_vm(self, vm_moref: str, num_cpus: int | None = None, memory_mb: int | None = None) -> None:
        vm = self._ref(vim.VirtualMachine, vm_moref)
        spec = vim.vm.ConfigSpec()
        if num_cpus is not None:
            spec.numCPUs = num_cpus
            spec.numCoresPerSocket = 1
        if memory_mb is not None:
            spec.memoryMB = memory_mb
        task = vm.ReconfigVM_Task(spec=spec)
        self._wait_for_task(task)

    def _ref(self, obj_type, moref: str):
        """Build a managed object reference directly from moref + session stub. O(1), no ContainerView."""
        with self._lock:
            stub = self._si._stub
        obj = obj_type(moref)
        obj._stub = stub
        return obj

    def _get_vm_by_moref(self, moref: str) -> vim.VirtualMachine:
        return self._ref(vim.VirtualMachine, moref)

    def _wait_for_task(self, task, timeout: int = 120) -> None:
        import time
        task_moref = task._moId  # save moref before original task ref becomes unusable
        deadline = time.time() + timeout
        while time.time() < deadline:
            # Always rebuild ref from current session stub — avoids stale stub issues
            task_ref = self._ref(vim.Task, task_moref)
            info = task_ref.info
            if info.state == vim.TaskInfo.State.success:
                return
            if info.state == vim.TaskInfo.State.error:
                raise RuntimeError(f"vCenter task failed: {info.error}")
            time.sleep(1)
        raise TimeoutError("vCenter task timed out")
