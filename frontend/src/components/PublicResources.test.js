import { mount, flushPromises } from '@vue/test-utils'
import { beforeEach, expect, it, vi } from 'vitest'
import ElementPlus from 'element-plus'
vi.mock('../api',()=>({http:{get:vi.fn()},download:vi.fn()}))
import { http } from '../api'
import PublicResources from './PublicResources.vue'
beforeEach(()=>vi.clearAllMocks())
it('参考政策显示未知费用和有效期，不冒充可报名课程',async()=>{
  http.get.mockResolvedValue({items:[{id:1,type:'policy',validity:'reference_only',applicable_region:'CN',title:'教师数字素养政策测试样例',url:'https://www.moe.gov.cn/example',summary:'离线页面测试',publisher:'教育部',publication_date:null,audience:null,hours:null,fee:null,valid_until:null,attachments:[{title:'附件',url:'https://www.moe.gov.cn/example.pdf'}],eligibility_note:'政策依据，不是课程，不产生个人培训完成记录。',collected_at:'2026-11-06T00:00:00Z',version_id:1}],total:1})
  const wrapper=mount(PublicResources,{props:{dimension:0,eligible:true},global:{plugins:[ElementPlus]}})
  await flushPromises()
  expect(http.get.mock.calls[0][1].params).toMatchObject({dimension:0,eligible:'true'})
  expect(wrapper.text()).toContain('未明确，不代表持续开放报名')
  expect(wrapper.text()).toContain('不是课程')
  expect(wrapper.text()).toContain('附件仅留存链接，正文待提取')
  expect(wrapper.find('a').attributes('rel')).toContain('noopener')
  wrapper.unmount()
})
it('已解析附件展示证据入口与过期活动，不继续显示待提取',async()=>{
  http.get.mockResolvedValue({items:[{id:2,type:'training_notice',validity:'event_ended',applicable_region:'CN',title:'AI培训附件测试',url:'https://teta.ncet.edu.cn/test',summary:'已解析PDF',audience:'中小学教师',hours:32,fee:'980元/人',publication_date:null,document_date:'2026-03-30',valid_until:null,activity_end:'2026-08-20',attachments:[{url:'https://res.teta.ncet.edu.cn/test.pdf',state:'parsed'}],pdf_artifacts:[{state:'parsed'}],field_evidence:{hours:[{page:2,quote:'总计32学时',method:'pdf_text',confidence:1,url:'https://res.teta.ncet.edu.cn/test.pdf'}]},collected_at:'2026-11-06T00:00:00Z',version_id:2}],total:1})
  const wrapper=mount(PublicResources,{attachTo:document.body,global:{plugins:[ElementPlus]}});await flushPromises()
  expect(wrapper.text()).toContain('附件已提取');expect(wrapper.text()).toContain('已过活动日期');expect(wrapper.text()).not.toContain('正文待提取')
  expect(wrapper.text()).toContain('2026-03-30');expect(wrapper.text()).toContain('32学时')
  await wrapper.findAll('button').find(b=>b.text().includes('查看字段')).trigger('click');await flushPromises()
  expect(document.body.textContent).toContain('总计32学时');wrapper.unmount()
})
