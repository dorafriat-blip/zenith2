import { defineStore } from 'pinia'
import { ref, computed } from 'vue'
import axios from 'axios'

interface LoginResponse {
  access_token: string
  user_id: string
  username: string
  groups: string[]
  expires_in: number
}

export const useAuthStore = defineStore('auth', () => {
  const token = ref<string | null>(localStorage.getItem('zenith_token'))
  const userId = ref<string | null>(localStorage.getItem('zenith_user_id'))
  const username = ref<string | null>(localStorage.getItem('zenith_username'))
  const groups = ref<string[]>(JSON.parse(localStorage.getItem('zenith_groups') || '[]'))

  const isAuthenticated = computed(() => !!token.value)

  function setAxiosAuth(t: string) {
    axios.defaults.headers.common['Authorization'] = `Bearer ${t}`
  }

  if (token.value) setAxiosAuth(token.value)

  async function login(user: string, password: string): Promise<void> {
    const res = await axios.post<LoginResponse>('/api/v1/auth/login', { username: user, password })
    token.value = res.data.access_token
    userId.value = res.data.user_id
    username.value = res.data.username
    groups.value = res.data.groups

    localStorage.setItem('zenith_token', res.data.access_token)
    localStorage.setItem('zenith_user_id', res.data.user_id)
    localStorage.setItem('zenith_username', res.data.username)
    localStorage.setItem('zenith_groups', JSON.stringify(res.data.groups))

    setAxiosAuth(res.data.access_token)
  }

  function logout(): void {
    token.value = null
    userId.value = null
    username.value = null
    groups.value = []
    localStorage.removeItem('zenith_token')
    localStorage.removeItem('zenith_user_id')
    localStorage.removeItem('zenith_username')
    localStorage.removeItem('zenith_groups')
    delete axios.defaults.headers.common['Authorization']
  }

  return { token, userId, username, groups, isAuthenticated, login, logout }
})
