import { defineStore } from 'pinia'

import { fetchMe, login as apiLogin, register as apiRegister } from '@/api'
import type { UserOut } from '@/types'

function readUser(): UserOut | null {
  try {
    const raw = localStorage.getItem('rk_user')
    return raw ? (JSON.parse(raw) as UserOut) : null
  } catch {
    return null
  }
}

export const useAuthStore = defineStore('auth', {
  state: () => ({
    token: localStorage.getItem('rk_token') || '',
    user: readUser(),
  }),
  getters: {
    isLoggedIn: (state) => Boolean(state.token),
  },
  actions: {
    setAuth(token: string, user: UserOut) {
      this.token = token
      this.user = user
      localStorage.setItem('rk_token', token)
      localStorage.setItem('rk_user', JSON.stringify(user))
    },
    setUser(user: UserOut) {
      this.user = user
      localStorage.setItem('rk_user', JSON.stringify(user))
    },
    async login(username: string, password: string) {
      const res = await apiLogin(username, password)
      this.setAuth(res.access_token, res.user)
    },
    async register(username: string, email: string, code: string, password: string) {
      const res = await apiRegister(username, email, code, password)
      this.setAuth(res.access_token, res.user)
    },
    async loadMe() {
      if (!this.token) return
      try {
        const user = await fetchMe()
        this.user = user
        localStorage.setItem('rk_user', JSON.stringify(user))
      } catch {
        // 401 由 http 拦截器统一处理
      }
    },
    logout() {
      this.token = ''
      this.user = null
      localStorage.removeItem('rk_token')
      localStorage.removeItem('rk_user')
    },
  },
})
