import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'Login', component: () => import('@/views/Login.vue'), meta: { public: true } },
    { path: '/', redirect: '/dashboard' },
    { path: '/dashboard', name: 'Dashboard', component: () => import('@/views/Dashboard.vue') },
    { path: '/inventory', name: 'Inventory', component: () => import('@/views/Inventory.vue') },
    { path: '/adapters', name: 'Adapters', component: () => import('@/views/AdapterManagement.vue') },
    { path: '/terminal', name: 'Terminal', component: () => import('@/views/Terminal.vue') },
    { path: '/graph', name: 'Graph', component: () => import('@/views/Graph.vue') },
    { path: '/workflows', name: 'Workflows', component: () => import('@/views/Workflows.vue') },
    { path: '/protection', name: 'DataProtection', component: () => import('@/views/Protection.vue') },
    { path: '/backup', name: 'Backup', component: () => import('@/views/Backup.vue') },
    { path: '/dr/plans', name: 'DrPlansList', component: () => import('@/views/dr/PlansList.vue') },
    { path: '/dr/plans/new', name: 'DrPlanWizard', component: () => import('@/views/dr/PlanWizard.vue') },
    { path: '/dr/plans/:id', name: 'DrPlanDetail', component: () => import('@/views/dr/PlanDetail.vue'), props: true },
    { path: '/dr/filters', name: 'DrSavedFilters', component: () => import('@/views/dr/SavedFilters.vue') },
    { path: '/metrics', name: 'Metrics', component: () => import('@/views/Metrics.vue') },
    { path: '/rbac', name: 'RBAC', component: () => import('@/views/RBAC.vue') },
    { path: '/secrets', name: 'Secrets', component: () => import('@/views/Secrets.vue') },
    { path: '/directory', name: 'SingleSignOn', component: () => import('@/views/ActiveDirectory.vue') },
    { path: '/system', name: 'System', component: () => import('@/views/System.vue') },
  ],
})

router.beforeEach((to) => {
  const auth = useAuthStore()
  if (!to.meta.public && !auth.isAuthenticated) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }
})

export default router
