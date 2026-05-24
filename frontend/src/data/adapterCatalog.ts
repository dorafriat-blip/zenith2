/**
 * Supported adapter types + versions. Single source of truth for the
 * register-adapter wizard. To add a new vendor/version, edit this file —
 * UI auto-picks it up.
 */

export interface AdapterVersion {
  value: string       // sent to backend as credentials.api_version
  label: string       // shown in the dropdown
  default?: boolean
}

export interface AdapterCatalogEntry {
  value: string
  label: string
  description: string
  versions: AdapterVersion[]
}

export const ADAPTER_CATALOG: AdapterCatalogEntry[] = [
  {
    value: 'vmware',
    label: 'VMware vCenter',
    description: 'vSphere VMs, hosts, datastores, networks',
    versions: [
      { value: '8.0', label: 'vSphere 8.0', default: true },
      { value: '7.0', label: 'vSphere 7.0' },
      { value: '6.7', label: 'vSphere 6.7' },
    ],
  },
  {
    value: 'kubernetes',
    label: 'Kubernetes',
    description: 'Clusters, nodes, pods, PVCs',
    versions: [
      { value: '1.31', label: 'Kubernetes 1.31', default: true },
      { value: '1.30', label: 'Kubernetes 1.30' },
      { value: '1.29', label: 'Kubernetes 1.29' },
      { value: '1.28', label: 'Kubernetes 1.28' },
      { value: '1.27', label: 'Kubernetes 1.27' },
    ],
  },
  {
    value: 'netapp',
    label: 'NetApp ONTAP',
    description: 'SVMs, volumes, aggregates, SnapMirror',
    versions: [
      { value: '9.15', label: 'ONTAP 9.15', default: true },
      { value: '9.14', label: 'ONTAP 9.14' },
      { value: '9.13', label: 'ONTAP 9.13' },
      { value: '9.12', label: 'ONTAP 9.12' },
      { value: '9.10', label: 'ONTAP 9.10' },
    ],
  },
  {
    value: 'network',
    label: 'Network Devices',
    description: 'Multi-vendor SSH (Cisco / Juniper / Arista / Aruba)',
    versions: [
      { value: 'multi', label: 'Multi-vendor SSH', default: true },
    ],
  },
  {
    value: 'veeam',
    label: 'Veeam Backup & Replication',
    description: 'Jobs, restore points, repositories',
    versions: [
      { value: '1.3-rev1', label: 'VBR 13 (API 1.3-rev1)', default: true },
      { value: '1.2-rev1', label: 'VBR 12 (API 1.2-rev1)' },
      { value: '1.0-rev2', label: 'VBR 11 (API 1.0-rev2)' },
    ],
  },
  {
    value: 'k10',
    label: 'Kasten K10',
    description: 'Kubernetes-native backup',
    versions: [
      { value: '7.0', label: 'K10 7.x', default: true },
      { value: '6.5', label: 'K10 6.5' },
    ],
  },
  {
    value: 'commvault',
    label: 'Commvault',
    description: 'CommCell backup intelligence',
    versions: [
      { value: '11.36', label: 'Commvault 11.36 (2024)', default: true },
      { value: '11.32', label: 'Commvault 11.32 (2023 LTS)' },
    ],
  },
]

export function getCatalogEntry(type: string): AdapterCatalogEntry | undefined {
  return ADAPTER_CATALOG.find((e) => e.value === type)
}

export function defaultVersion(type: string): string {
  const e = getCatalogEntry(type)
  if (!e) return ''
  return (e.versions.find((v) => v.default) || e.versions[0])?.value || ''
}
