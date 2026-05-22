import { ref } from 'vue'

const _dark = ref(localStorage.getItem('zenith-theme') === 'dark')

// Apply immediately so there's no flash on load
if (_dark.value) document.documentElement.classList.add('dark')

export function useTheme() {
  function toggleDark() {
    _dark.value = !_dark.value
    document.documentElement.classList.toggle('dark', _dark.value)
    localStorage.setItem('zenith-theme', _dark.value ? 'dark' : 'light')
  }
  return { isDark: _dark, toggleDark }
}
