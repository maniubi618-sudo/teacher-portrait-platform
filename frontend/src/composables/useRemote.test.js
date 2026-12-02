import { describe,it,expect,vi,beforeEach,afterEach } from 'vitest'
import { defineComponent,nextTick } from 'vue'
import { mount,flushPromises } from '@vue/test-utils'
import { createPinia,setActivePinia } from 'pinia'
vi.mock('../api',()=>({http:{get:vi.fn()}}))
import { http } from '../api'
import { useRemote } from './useRemote'
import { useFilters } from '../stores/filters'
describe('筛选请求与并发结果',()=>{
  beforeEach(()=>{vi.useFakeTimers();vi.clearAllMocks();setActivePinia(createPinia())})
  afterEach(()=>vi.useRealTimers())
  it('连续筛选只发一次新请求，旧响应不能覆盖新结果',async()=>{
    const resolvers=[]
    http.get.mockImplementation(()=>new Promise(resolve=>resolvers.push(resolve)))
    let remote
    const component=mount(defineComponent({setup(){remote=useRemote('/dashboard');return()=>null}}))
    expect(http.get).toHaveBeenCalledTimes(1)
    const filters=useFilters();filters.patch({province:'460000'});await nextTick();filters.patch({city:'460100'});await nextTick()
    await vi.advanceTimersByTimeAsync(201);expect(http.get).toHaveBeenCalledTimes(2)
    resolvers[1]({marker:'new'});await flushPromises();resolvers[0]({marker:'old'});await flushPromises()
    expect(remote.data.value.marker).toBe('new');component.unmount()
  })
})
