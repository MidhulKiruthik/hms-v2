import api from './axios'

export const authAPI = {
  login(username, password) {
    return api.post('/auth/login', { username, password })
  },

  refresh(refreshToken) {
    return api.post('/auth/refresh', { refresh_token: refreshToken })
  },

  logout(refreshToken) {
    return api.post('/auth/logout', { refresh_token: refreshToken })
  },

  logoutAll() {
    return api.post('/auth/logout-all')
  },

  register(userData) {
    return api.post('/auth/register', userData)
  },

  getCurrentUser() {
    return api.get('/auth/me')
  }
}

