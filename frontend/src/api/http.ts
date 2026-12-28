import axios from 'axios'

export const http = axios.create({
  baseURL: '/api',
  timeout: 30000,
})

http.interceptors.request.use((config) => {
  const token = localStorage.getItem('rk_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

http.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('rk_token')
      localStorage.removeItem('rk_user')
      if (!window.location.pathname.startsWith('/login')) {
        window.location.href = '/login'
      }
    }
    if (error.response?.status === 403) {
      const detail = (error.response.data as { detail?: unknown } | undefined)?.detail
      if (typeof detail === 'string' && detail.includes('禁止登录')) {
        localStorage.removeItem('rk_token')
        localStorage.removeItem('rk_user')
        if (!window.location.pathname.startsWith('/login')) {
          window.location.href = '/login'
        }
      }
    }
    return Promise.reject(error)
  },
)

export function apiErrorMessage(error: unknown, fallback = '请求失败'): string {
  if (axios.isAxiosError(error)) {
    const detail = (error.response?.data as { detail?: unknown } | undefined)?.detail
    if (typeof detail === 'string') return detail
    if (typeof detail === 'object' && detail !== null) return JSON.stringify(detail)
    if (error.message) return error.message
  }
  if (error instanceof Error && error.message) return error.message
  return fallback
}
