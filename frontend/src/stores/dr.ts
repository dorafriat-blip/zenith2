import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import { drApi, type FailoverPlan, type SavedFilter, type PlanExecution } from '@/api/client'

export const useDrStore = defineStore('dr', () => {
  const plans = ref<FailoverPlan[]>([])
  const filters = ref<SavedFilter[]>([])
  const executions = ref<Record<string, PlanExecution[]>>({})
  const tagCatalog = ref<{ tags_by_source: Record<string, string[]>; tag_counts: Record<string, number>; all_tags: string[] } | null>(null)
  const eligibleTypes = ref<string[]>([])

  const loading = ref(false)
  const error = ref<string | null>(null)

  const totalPlans = computed(() => plans.value.length)
  const draftCount = computed(() => plans.value.filter((p) => p.status === 'draft').length)
  const readyCount = computed(() => plans.value.filter((p) => p.status === 'ready').length)
  const executingCount = computed(() => plans.value.filter((p) => p.status === 'executing').length)
  const failedCount = computed(() => plans.value.filter((p) => p.status === 'failed').length)

  async function fetchPlans() {
    loading.value = true
    error.value = null
    try {
      const { data } = await drApi.listPlans()
      plans.value = data
    } catch (e: any) {
      error.value = e?.message || 'Failed to load plans'
    } finally {
      loading.value = false
    }
  }

  async function fetchFilters() {
    try {
      const { data } = await drApi.listFilters()
      filters.value = data
    } catch (e) { /* ignore */ }
  }

  async function fetchTagCatalog() {
    try {
      const { data } = await drApi.tagCatalog()
      tagCatalog.value = data
    } catch (e) { /* ignore */ }
  }

  async function fetchEligibleTypes() {
    if (eligibleTypes.value.length) return
    try {
      const { data } = await drApi.eligibleTypes()
      eligibleTypes.value = data.types
    } catch (e) { /* ignore */ }
  }

  async function deletePlan(id: string) {
    await drApi.deletePlan(id)
    plans.value = plans.value.filter((p) => p.id !== id)
  }

  async function fetchExecutions(planId: string) {
    try {
      const { data } = await drApi.listExecutions(planId)
      executions.value[planId] = data
    } catch (e) { /* ignore */ }
  }

  return {
    plans, filters, executions, tagCatalog, eligibleTypes,
    loading, error,
    totalPlans, draftCount, readyCount, executingCount, failedCount,
    fetchPlans, fetchFilters, fetchTagCatalog, fetchEligibleTypes,
    deletePlan, fetchExecutions,
  }
})
