import { defineStore } from 'pinia'

export type ThemeMode = 'light' | 'dark'

const STORAGE_KEY = 'rk_theme'

function readMode(): ThemeMode {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'light' || saved === 'dark') return saved
  } catch {
    // localStorage 不可用时回退到系统偏好
  }
  return window.matchMedia?.('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'
}

function applyMode(mode: ThemeMode) {
  const root = document.documentElement
  root.classList.toggle('dark', mode === 'dark')
  root.dataset.theme = mode
  root.style.colorScheme = mode
}

export const useThemeStore = defineStore('theme', {
  state: () => {
    const mode = readMode()
    applyMode(mode)
    return { mode }
  },
  getters: {
    isDark: (state) => state.mode === 'dark',
  },
  actions: {
    setMode(mode: ThemeMode) {
      this.mode = mode
      applyMode(mode)
      try {
        localStorage.setItem(STORAGE_KEY, mode)
      } catch {
        // 忽略存储失败
      }
    },
    toggle() {
      this.setMode(this.mode === 'dark' ? 'light' : 'dark')
    },
  },
})
