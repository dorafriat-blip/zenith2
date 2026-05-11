import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

export interface Entity {
  id: string
  type: string
  external_id: string
  source_adapter_id: string
  name: string
  status: 'active' | 'inactive' | 'unknown' | 'error' | 'maintenance'
  metadata: Record<string, any>
  tags: string[]
  user_tags: string[]
  all_tags: string[]
  type_data: Record<string, any>
  created_at: string
  updated_at: string
  last_seen_at: string
}

export type Tab = 'vms' | 'templates' | 'hosts' | 'storage' | 'network' | 'kubernetes' | 'backup'
export const ALL_TABS: Tab[] = ['vms', 'templates', 'hosts', 'storage', 'network', 'kubernetes', 'backup']

export const useInventoryStore = defineStore('inventory', () => {
  const entities = ref<Record<Tab, Entity[]>>({
    vms: [], templates: [], hosts: [], storage: [], network: [], kubernetes: [], backup: [],
  })
  const loading = ref<Record<Tab, boolean>>({
    vms: false, templates: false, hosts: false, storage: false, network: false, kubernetes: false, backup: false,
  })
  const error = ref<string | null>(null)

  const totalVMs = computed(() => entities.value.vms.length)
  const totalHosts = computed(() => entities.value.hosts.length)
  const totalEntities = computed(() =>
    Object.values(entities.value).reduce((sum, arr) => sum + arr.length, 0)
  )

  async function fetchTab(tab: Tab) {
    loading.value[tab] = true
    error.value = null
    try {
      let data: Entity[] = []
      switch (tab) {
        case 'vms':
          data = (await axios.get('/api/v1/inventory/vms')).data; break
        case 'templates':
          data = (await axios.get('/api/v1/inventory/templates')).data; break
        case 'hosts':
          data = (await axios.get('/api/v1/inventory/hosts')).data; break
        case 'storage': {
          const [v, l, d] = await Promise.all([
            axios.get('/api/v1/inventory/storage/volumes'),
            axios.get('/api/v1/inventory/storage/luns'),
            axios.get('/api/v1/inventory/storage/datastores'),
          ])
          data = [...v.data, ...l.data, ...d.data]; break
        }
        case 'network': {
          const [devs, ports, vlans] = await Promise.all([
            axios.get('/api/v1/inventory/network/devices'),
            axios.get('/api/v1/inventory/network/ports'),
            axios.get('/api/v1/inventory/network/vlans'),
          ])
          data = [...devs.data, ...ports.data, ...vlans.data]; break
        }
        case 'kubernetes': {
          const [c, n, p] = await Promise.all([
            axios.get('/api/v1/inventory/kubernetes/clusters'),
            axios.get('/api/v1/inventory/kubernetes/nodes'),
            axios.get('/api/v1/inventory/kubernetes/pods'),
          ])
          data = [...c.data, ...n.data, ...p.data]; break
        }
        case 'backup': {
          const [j, r] = await Promise.all([
            axios.get('/api/v1/inventory/backup/jobs'),
            axios.get('/api/v1/inventory/backup/restore-points'),
          ])
          data = [...j.data, ...r.data]; break
        }
      }
      entities.value[tab] = data
    } catch (e: any) {
      error.value = e.response?.data?.detail || e.message
    } finally {
      loading.value[tab] = false
    }
  }

  async function fetchAll() {
    await Promise.all(ALL_TABS.map(fetchTab))
  }

  async function search(q: string, tab?: Tab): Promise<Entity[]> {
    const params: Record<string, string> = { q }
    const typeMap: Record<Tab, string> = {
      vms: 'virtual_machine', hosts: 'host', storage: 'volume',
      network: 'network_device', kubernetes: 'kubernetes_cluster', backup: 'backup_job',
    }
    if (tab) params.entity_type = typeMap[tab]
    const res = await axios.get('/api/v1/inventory/search', { params })
    return res.data
  }

  return { entities, loading, error, totalVMs, totalHosts, totalEntities, fetchTab, fetchAll, search }
})
