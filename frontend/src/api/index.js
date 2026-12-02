import axios from 'axios'
export const http = axios.create({ baseURL: '/api', timeout: 60000 })
http.interceptors.request.use(config => {
  const token = sessionStorage.getItem('token')
  if (token) config.headers.Authorization = 'Bearer ' + token
  return config
})
http.interceptors.response.use(response => response.data.data, error => {
  if (error.response?.status === 401 && !error.config?.url.includes('/auth/login')) {
    sessionStorage.removeItem('token')
    window.location.assign('/login')
  }
  return Promise.reject(new Error(error.response?.data?.error?.message || error.message || '服务暂不可用'))
})
export async function download(path, params, name) {
  const token = sessionStorage.getItem('token')
  const query = new URLSearchParams(Object.entries(params || {}).filter(([,v]) => v !== '' && v != null)).toString()
  const response = await fetch('/api' + path + (query ? '?' + query : ''), { headers: { Authorization: 'Bearer ' + token } })
  if (!response.ok) throw new Error((await response.json()).error?.message || '下载失败')
  const url = URL.createObjectURL(await response.blob())
  const a = document.createElement('a'); a.href = url; a.download = name; a.click(); URL.revokeObjectURL(url)
}
