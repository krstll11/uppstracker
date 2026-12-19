import axios from 'axios'

export const TOKEN_KEY = 'jobflow_token'
export const USER_KEY = 'jobflow_user'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  timeout: 15000,
  headers: { 'Content-Type': 'application/json' },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem(TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const status = error?.response?.status
    const url = String(error?.config?.url || '')
    const isAuthRequest =
      url.includes('/auth/login') || url.includes('/auth/register') || url.includes('/auth/me')
    if (status === 401 && !isAuthRequest) {
      localStorage.removeItem(TOKEN_KEY)
      localStorage.removeItem(USER_KEY)
      if (window.location.pathname !== '/login') {
        window.location.assign('/login')
      }
    }
    return Promise.reject(error)
  },
)

export function getApiError(error) {
  const response = error?.response
  if (!response) {
    return {
      status: 0,
      message: 'Не удалось связаться с сервером. Проверьте подключение и попробуйте снова.',
    }
  }
  const data = response.data
  let message = typeof data?.detail === 'string' ? data.detail : ''
  if (!message && Array.isArray(data?.errors) && data.errors.length) {
    message = data.errors.map((item) => item.message).filter(Boolean).join('; ')
  }
  if (!message && Array.isArray(data?.detail)) {
    message = data.detail
      .map((item) => (typeof item === 'string' ? item : item?.msg))
      .filter(Boolean)
      .join('; ')
  }
  if (!message) {
    if (response.status === 429) message = 'Слишком много попыток. Попробуйте позже.'
    else if (response.status >= 500) message = 'Сервер временно недоступен. Попробуйте позже.'
    else message = 'Не удалось выполнить действие. Попробуйте ещё раз.'
  }
  return { status: response.status, message }
}

export default api
