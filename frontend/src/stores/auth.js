import { defineStore } from 'pinia'
import { http } from '../api'
export const useAuth = defineStore('auth', {
  state: () => ({ user: null }),
  actions: {
    async load() { this.user = await http.get('/auth/me'); return this.user },
    async login(form) { const data = await http.post('/auth/login', form); sessionStorage.setItem('token', data.token); this.user = data.user },
    async logout() { try { await http.post('/auth/logout') } finally { sessionStorage.removeItem('token'); this.user = null } }
  }
})
