import axios from 'axios'
import router from '../router'

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json'
  }
})

// Request interceptor to add JWT token and prevent caching
api.interceptors.request.use(
  config => {
    const token = localStorage.getItem('token')
    if (token) {
      config.headers.Authorization = `Bearer ${token}`
    }
    config.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate, max-age=0'
    config.headers['Pragma'] = 'no-cache'
    config.headers['Expires'] = '0'
    config.headers['X-Request-ID'] = `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
    return config
  },
  error => {
    return Promise.reject(error)
  }
)

// Response interceptor to handle errors and prevent caching
api.interceptors.response.use(
  response => {
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response
  },
  error => {
    if (error.response && error.response.status === 401) {
      const originalRequest = error.config || {}
      const refreshToken = localStorage.getItem('refresh_token')

      if (!originalRequest._retry && refreshToken) {
        originalRequest._retry = true
        return axios.post('/api/auth/refresh', { refresh_token: refreshToken })
          .then(({ data }) => {
            const nextAccess = data?.access_token
            const nextRefresh = data?.refresh_token
            if (nextAccess) localStorage.setItem('token', nextAccess)
            if (nextRefresh) localStorage.setItem('refresh_token', nextRefresh)
            originalRequest.headers = originalRequest.headers || {}
            originalRequest.headers.Authorization = `Bearer ${nextAccess}`
            return api(originalRequest)
          })
          .catch(() => {
            localStorage.removeItem('token')
            localStorage.removeItem('refresh_token')
            localStorage.removeItem('user')
            if (router.currentRoute.value.path !== '/login') {
              router.push('/login')
            }
            return Promise.reject(error)
          })
      }

      localStorage.removeItem('token')
      localStorage.removeItem('refresh_token')
      localStorage.removeItem('user')
      if (router.currentRoute.value.path !== '/login') {
        router.push('/login')
      }
    }
    return Promise.reject(error)
  }
)

export default api
