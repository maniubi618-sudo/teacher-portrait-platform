import { describe,it,expect,beforeEach } from 'vitest'
import { createPinia,setActivePinia } from 'pinia'
import { useFilters,cleanParams } from './filters'
describe('全局联动筛选',()=>{
  beforeEach(()=>setActivePinia(createPinia()))
  it('保留有效零值，去除空筛选',()=>expect(cleanParams({years_min:0,school_id:'',grade:null,subject_id:2})).toEqual({years_min:0,subject_id:2}))
  it('地区下钻更新条件，重置恢复演示时间窗',()=>{
    const filters=useFilters();filters.patch({province:'460000',city:'460100',years_min:0})
    expect(filters.query.city).toBe('460100');expect(filters.query.years_min).toBe(0)
    filters.reset();expect(filters.query).toEqual({start_date:'2026-05-01',end_date:'2026-10-31'})
  })
})
