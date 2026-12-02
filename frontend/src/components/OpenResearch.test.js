import { mount,flushPromises } from '@vue/test-utils'
import { expect,it,vi } from 'vitest'
import ElementPlus from 'element-plus'
vi.mock('./ChartCard.vue',()=>({default:{template:'<div />'}}))
vi.mock('../api',()=>({http:{get:vi.fn()},download:vi.fn()}))
import { http } from '../api'
import OpenResearch from './OpenResearch.vue'
it('外部科研样本显示独立对象、许可及量表假设，禁止冒充海南样本',async()=>{
 http.get.mockResolvedValue({notice:'外部科研样本，不是海南教师样本',items:[{id:1,population:'印度尼西亚小学教师',name:'离线测试数据',sample_count:30,licence:'CC BY 4.0',url:'https://zenodo.org/records/21076929',attribution:'作者署名',files:[{name:'sample.csv',input_rows:31,accepted_rows:30,excluded_rows:1,publisher_checksum:'md5:test'}],preview:[],summary:{item_count:1,item_codes:['P1'],items:[{key:'P1',n:30,mean:3,std:1,distribution:{1:2,2:5,3:16,4:5,5:2}}],interpretation:'原题号，不合成四维得分',range_check:'量表端点未知，1—5为演示质检假设',sample_handling:'文件不重复计样'}}]})
 const wrapper=mount(OpenResearch,{global:{plugins:[ElementPlus],stubs:{ChartCard:true}}});await flushPromises()
 expect(wrapper.text()).toContain('印度尼西亚小学教师');expect(wrapper.text()).toContain('外部样本 · 非海南教师');expect(wrapper.text()).toContain('CC BY 4.0');expect(wrapper.text()).toContain('演示质检假设');expect(wrapper.text()).toContain('文件不重复计样')
 wrapper.unmount()
})
