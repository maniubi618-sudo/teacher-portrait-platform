import { defineComponent, ref, nextTick } from 'vue'
import { mount, flushPromises } from '@vue/test-utils'
import { beforeEach, expect, it, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
vi.mock('../api',()=>({http:{get:vi.fn()}}))
import { http } from '../api'
import { usePublicQuery } from './usePublicQuery'
import { useFilters } from '../stores/filters'
beforeEach(()=>{vi.clearAllMocks();setActivePinia(createPinia())})
it('公开年度请求独立于教师筛选，并随自身年度切换',async()=>{
  http.get.mockResolvedValue({items:[]})
  const year=ref(2025)
  const wrapper=mount(defineComponent({setup(){usePublicQuery('/public/statistics',()=>({year:year.value,education_stage:'junior'}));return()=>null}}))
  await flushPromises()
  useFilters().patch({subject_id:3,years_min:10,start_date:'2026-10-01'})
  await nextTick()
  expect(http.get).toHaveBeenCalledTimes(1)
  year.value=2024;await nextTick();await flushPromises()
  expect(http.get).toHaveBeenLastCalledWith('/public/statistics',expect.objectContaining({params:{year:2024,education_stage:'junior'}}))
  wrapper.unmount()
})
it('切换时取消旧请求，卸载后停止更新，接口错误可重试',async()=>{
  const year=ref(2025), resolves=[]
  http.get.mockImplementation(()=>new Promise(resolve=>resolves.push(resolve)))
  let query
  const wrapper=mount(defineComponent({setup(){query=usePublicQuery('/public/statistics',()=>({year:year.value}));return()=>null}}))
  const firstSignal=http.get.mock.calls[0][1].signal
  year.value=2024;await nextTick()
  expect(firstSignal.aborted).toBe(true)
  resolves[1]({year:2024});await flushPromises();resolves[0]({year:2025});await flushPromises()
  expect(query.data.value.year).toBe(2024)
  http.get.mockRejectedValueOnce(new Error('来源服务不可用'));await query.reload()
  expect(query.error.value).toBe('来源服务不可用')
  http.get.mockResolvedValueOnce({year:2024});await query.reload()
  expect(query.error.value).toBe('')
  wrapper.unmount();expect(http.get.mock.lastCall[1].signal.aborted).toBe(true)
})
