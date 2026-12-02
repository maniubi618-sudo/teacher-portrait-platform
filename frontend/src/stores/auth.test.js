import { describe, it, expect, vi, beforeEach } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
vi.mock('../api', () => ({ http: { post: vi.fn(), get: vi.fn() } }))
import { http } from '../api'
import { useAuth } from './auth'
describe('登录会话', () => {
  beforeEach(() => { setActivePinia(createPinia()); sessionStorage.clear(); vi.clearAllMocks() })
  it('保存服务端令牌与用户，退出时清理本地会话', async () => {
    http.post.mockResolvedValueOnce({ token: 'test-token', user: { role: 'teacher' } }).mockResolvedValueOnce({})
    const auth = useAuth(); await auth.login({ username: 'teacher', password: 'test' })
    expect(sessionStorage.getItem('token')).toBe('test-token')
    expect(auth.user.role).toBe('teacher')
    await auth.logout()
    expect(auth.user).toBeNull(); expect(sessionStorage.getItem('token')).toBeNull()
  })
  it('登录失败不创建本地令牌', async () => {
    http.post.mockRejectedValueOnce(new Error('用户名或密码错误'))
    await expect(useAuth().login({})).rejects.toThrow('用户名或密码错误')
    expect(sessionStorage.getItem('token')).toBeNull()
  })
})
