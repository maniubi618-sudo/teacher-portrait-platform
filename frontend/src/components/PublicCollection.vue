<script setup>
import { ref, onMounted, onScopeDispose } from 'vue'
import { ElMessage } from 'element-plus'
import { http } from '../api'
import PageState from './PageState.vue'
const props=defineProps({view:{type:String,default:'sources'}}),emit=defineEmits(['view-runs'])
const sources=ref([]), schedules=ref([]), runs=ref([]), total=ref(0), page=ref(1), runtime=ref(null), selected=ref([]), loading=ref(false), error=ref(''), busy=ref(false)
const scheduleOpen=ref(false), scheduleName=ref(''), scheduleForm=ref({})
const sourceOpen=ref(false), sourceForm=ref({}), detail=ref(null), detailOpen=ref(false)
let timer, disposed=false, fetching=false, initialized=false, controller
const statusName=s=>({queued:'排队等待',running:'正在处理',succeeded:'采集完成',partial:'部分成功',failed:'采集失败',no_updates:'无更新',interrupted:'已中断',available:'可访问',archived:'已入库原件 · 实时状态见说明',restricted:'访问受限',unknown:'待检查',error:'访问失败',new:'新增版本',updated:'修订版本',unchanged:'无更新'}[s] || s)
const qualityField=(field='')=>field.split('.').map(key=>({primary:'小学',junior:'初中',senior:'普通高中',student_teacher_ratio:'生师比',schools:'学校数',teachers:'专任教师数',students:'在校生数',attachment:'附件',publication_date:'发布日期'}[key] || key)).join(' · ')
const statusType=s=>['failed','error','restricted'].includes(s)?'danger':['partial','queued','interrupted'].includes(s)?'warning':s==='running'?'primary':'success'
const triggerName=s=>({manual:'网页手动',scheduled:'定时计划',retry:'失败重试',cli:'命令行',raw_replay:'已下载原件重放'}[s] || s)
const localTime=s=>s?new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):'—'
const name=id=>sources.value.find(s=>s.id===id)?.name || id
async function refresh(silent=false) {
  if(fetching || disposed)return
  clearTimeout(timer);fetching=true;loading.value=!silent;error.value=''
  controller=new AbortController()
  try {
    const options={signal:controller.signal}
    const [a,b,c]=await Promise.all([http.get('/collection/sources',options),http.get('/collection/schedules',options),http.get('/collection/runs',{...options,params:{page:page.value,page_size:10}})])
    if(disposed)return
    sources.value=[...a.items].sort((a,b)=>Number(b.enabled)-Number(a.enabled));runtime.value=a.runtime;schedules.value=b.items;runs.value=c.items;total.value=c.total
    if(!initialized){
      const enabled = a.items.filter(source=>source.enabled)
      selected.value = enabled.length<=20 ? enabled.map(source=>source.id) : []
      initialized=true
    }
    if(detailOpen.value && detail.value && ['running','queued'].includes(detail.value.status)) detail.value=await http.get('/collection/runs/'+detail.value.id,options)
  }catch(e){if(!disposed)error.value=e.message}finally{
    fetching=false;if(!disposed){loading.value=false;timer=setTimeout(()=>refresh(true),runs.value.some(r=>['queued','running'].includes(r.status))?3000:15000)}
  }
}
onMounted(()=>refresh())
onScopeDispose(()=>{disposed=true;clearTimeout(timer);controller?.abort()})
async function action(fn) {busy.value=true;try{await fn();await refresh(true)}catch(e){ElMessage.error(e.message)}finally{busy.value=false}}
function collect(ids=selected.value) {return action(async()=>{
  if(ids.length>20) throw new Error('每次请选择不超过20个来源')
  const result=await http.post('/collection/runs',{source_ids:ids})
  ElMessage.success(result.runtime.online?'任务已提交，采集服务将逐源处理':'任务已排队，请启动独立采集服务')
  emit('view-runs')
})}
function openSchedule(source) {
  scheduleForm.value={...schedules.value.find(s=>s.source_id===source.id)}
  scheduleName.value=source.name;scheduleOpen.value=true
}
async function saveSchedule(){await action(async()=>{
  await http.put('/collection/schedules/'+scheduleForm.value.source_id,scheduleForm.value)
  scheduleOpen.value=false;ElMessage.success('北京时间定时计划已保存')
})}
function openSource(source){sourceForm.value={id:source.id,name:source.name,enabled:source.enabled,entries:source.entry_urls.join('\n'),directories:source.discovery_urls.join('\n')};sourceOpen.value=true}
async function saveSource(){await action(async()=>{
  const form=sourceForm.value
  await http.patch('/collection/sources/'+form.id,{enabled:form.enabled,entry_urls:form.entries.split('\n').map(s=>s.trim()).filter(Boolean),discovery_urls:form.directories.split('\n').map(s=>s.trim()).filter(Boolean)})
  sourceOpen.value=false;ElMessage.success('登记入口已保存')
})}
async function showDetail(row){try{detail.value=await http.get('/collection/runs/'+row.id);detailOpen.value=true}catch(e){ElMessage.error(e.message)}}
async function retry(row){await action(async()=>{await http.post('/collection/runs/'+row.id+'/retry');ElMessage.success('失败页面已重新排队，成功页面不会重复写入')})}
const schedule=id=>schedules.value.find(s=>s.source_id===id)
const weekdays=['周一','周二','周三','周四','周五','周六','周日']
const clock=s=>String(s?.hour || 0).padStart(2,'0')+':'+String(s?.minute || 0).padStart(2,'0')
</script>
<template><div class="public-intro"><div><span class="eyebrow">PUBLIC DATA PIPELINE</span><h2>{{ {sources:'公开来源 · 增量采集',schedules:'定时更新计划',runs:'采集任务与质量追踪'}[view] }}</h2><p>发现页面 → 采集原文 → 清洗校验 → 分层入库 → 发布引用</p></div><el-tag type="success" effect="plain">公开资料 · 独立仓库</el-tag></div>
  <PageState :error="error" @retry="refresh()" />
  <section class="collector-status" :class="{offline:!runtime?.online}"><span class="status-dot"></span><div><b>{{ runtime?.message || '正在检查采集服务' }}</b><p>心跳 {{ localTime(runtime?.heartbeat_at) }} · 北京时间 · 计划由独立服务执行</p></div><el-button @click="refresh()" :loading="loading">刷新状态</el-button></section>
  <template v-if="view==='sources'"><section class="panel"><div class="panel-heading"><div><h3>已登记的公开来源</h3><p>每批最多20个来源，每源最多30个详情页。失败时保留上次成功数据。</p></div><el-button type="primary" :loading="busy"  :disabled="!selected.length || selected.length>20" @click="collect()">采集所选来源</el-button></div>
    <div class="source-grid" v-loading="loading"><article class="source-item" v-for="source in sources" :key="source.id"><div class="source-item-top"><el-checkbox v-model="selected" :value="source.id" :disabled="!source.enabled" :aria-label="'选择'+source.name" /><el-tag :type="source.enabled?statusType(source.availability):'info'" size="small">{{ source.enabled?statusName(source.availability):'已关闭' }}</el-tag></div><h3>{{ source.name }}</h3><p>{{ ({statistics:'年度统计公报',county_bulletin:'市县统计公报',teacher_portal:'教师学习入口',training:'培训公告与PDF',policy:'政策与标准',yearbook:'海南统计年鉴',learning:'公开课程目录',indicator:'数字化背景指标',research:'外部开放科研样本'})[source.kind] || source.kind }} · 规则 {{ source.parser_version }} · 公开版本 {{ source.public_version }}</p><dl><dt>登记入口</dt><dd>{{ source.entry_urls.length }}个详情 / {{ source.discovery_urls.length }}个目录</dd><dt>最近成功</dt><dd>{{ localTime(source.last_success) }}</dd></dl><div class="source-error" v-if="source.last_error">{{ source.last_error }}</div><div class="source-actions"><el-button size="small" @click="openSource(source)">来源配置</el-button><el-button size="small" :disabled="!source.enabled" @click="openSchedule(source)">设置周期</el-button><el-button size="small" type="primary" plain :disabled="!source.enabled" :loading="busy" @click="collect([source.id])">立即采集</el-button></div></article></div>
  </section><div class="method-note">公开资料独立于500名模拟教师的使用日志、问卷和培训记录。海南省教育厅候选入口因403默认关闭；启用不等于采集成功。已适配公告PDF文本与扫描页OCR。年鉴首次下载约23MB与325MB，解析失败保留缺项；未安装OCR时扫描页标为待提取。外部科研样本独立存储，不属于官方教育统计。</div></template>
  <section class="panel" v-if="view==='schedules'"><div class="panel-heading"><div><h3>按来源配置周期</h3><p>每日或每周的指定时间，统一北京时间；初始关闭，保存并启用后生效</p></div></div><el-table :data="sources" stripe v-loading="loading"><el-table-column prop="name" label="来源" min-width="260" /><el-table-column label="状态" width="110"><template #default="{row}"><el-tag :type="schedule(row.id)?.enabled?'success':'info'">{{ schedule(row.id)?.enabled?'已启用':'已关闭' }}</el-tag></template></el-table-column><el-table-column label="运行周期" width="180"><template #default="{row}">{{ schedule(row.id)?.frequency==='weekly'?'每'+weekdays[schedule(row.id)?.weekday]:'每日' }} {{ clock(schedule(row.id)) }}</template></el-table-column><el-table-column label="下次执行（北京时间）" min-width="190"><template #default="{row}">{{ localTime(schedule(row.id)?.next_run_at) }}</template></el-table-column><el-table-column label="配置" width="120"><template #default="{row}"><el-button link type="primary" :disabled="!row.enabled" @click="openSchedule(row)">编辑计划</el-button></template></el-table-column></el-table><div class="method-note">服务关闭期间不运行。恢复时合并补跑最近一次到期计划，然后恢复周期；同一来源的手动、定时、重试任务互斥。网页服务器本身不会启动调度器。</div></section>
  <section class="panel" v-if="view==='runs'"><div class="panel-heading"><div><h3>采集任务记录</h3><p>进度来自已处理页面数量；排队时等待独立服务，不显示估算百分比</p></div><span class="muted">{{ total }} 个任务</span></div><el-table :data="runs" stripe v-loading="loading"><el-table-column label="来源" min-width="230"><template #default="{row}">{{ name(row.source_id) }}</template></el-table-column><el-table-column label="状态 / 当前阶段" min-width="160"><template #default="{row}"><el-tag size="small" :type="statusType(row.status)">{{ statusName(row.status) }}</el-tag><div class="chart-note">{{ row.stage }}</div></template></el-table-column><el-table-column label="页面处理" width="140"><template #default="{row}">{{ row.report.processed }} / {{ Math.min(row.report.discovered,30) }}<div class="chart-note">新增{{ row.report.new }} · 修订{{ row.report.updated }}</div></template></el-table-column><el-table-column label="失败 / 问题" width="115"><template #default="{row}">{{ row.report.failed }} / {{ row.report.quality_issues || 0 }}</template></el-table-column><el-table-column label="提交时间（北京时间）" width="185"><template #default="{row}">{{ localTime(row.created_at) }}<div class="chart-note">{{ triggerName(row.trigger) }}</div></template></el-table-column><el-table-column label="操作" width="135"><template #default="{row}"><el-button link type="primary" @click="showDetail(row)">详情</el-button><el-button v-if="['partial','failed','interrupted'].includes(row.status)" link type="warning" :loading="busy" @click="retry(row)">重试失败</el-button></template></el-table-column></el-table><el-pagination v-model:current-page="page" :page-size="10" :total="total" layout="total, prev, pager, next" @current-change="refresh()" /></section>
  <el-dialog v-model="scheduleOpen" :title="'定时计划 · '+scheduleName" width="530px"><el-form label-width="100px"><el-form-item label="启用计划"><el-switch v-model="scheduleForm.enabled" /></el-form-item><el-form-item label="运行周期"><el-radio-group v-model="scheduleForm.frequency"><el-radio value="daily">每日</el-radio><el-radio value="weekly">每周</el-radio></el-radio-group></el-form-item><el-form-item v-if="scheduleForm.frequency==='weekly'" label="星期"><el-select v-model="scheduleForm.weekday"><el-option v-for="(label,i) in weekdays" :key="i" :label="label" :value="i" /></el-select></el-form-item><el-form-item label="北京时间"><el-input-number v-model="scheduleForm.hour" :min="0" :max="23" aria-label="计划小时" style="width:120px" /><span style="margin:0 8px">:</span><el-input-number v-model="scheduleForm.minute" :min="0" :max="59" aria-label="计划分钟" style="width:120px" /></el-form-item></el-form><div class="method-note">需要独立采集服务在线才能执行。首次不自动启用，已停用来源无法运行计划。</div><template #footer><el-button @click="scheduleOpen=false">取消</el-button><el-button type="primary" :loading="busy" @click="saveSchedule">保存定时计划</el-button></template></el-dialog>
  <el-dialog v-model="sourceOpen" title="公开来源配置" width="660px"><h3>{{ sourceForm.name }}</h3><el-form label-position="top"><el-form-item label="启用来源"><el-switch v-model="sourceForm.enabled" /></el-form-item><el-form-item label="详情种子链接（每行一个）"><el-input v-model="sourceForm.entries" type="textarea" :rows="5" /></el-form-item><el-form-item label="目录发现入口（每行一个）"><el-input v-model="sourceForm.directories" type="textarea" :rows="3" /></el-form-item></el-form><div class="method-note">仅接受已登记来源域名的HTTPS地址，不会扩展为全网采集。关闭来源也会关闭其定时计划。配置修改记录在后续任务的来源快照中。</div><template #footer><el-button @click="sourceOpen=false">取消</el-button><el-button type="primary" :loading="busy" @click="saveSource">保存来源配置</el-button></template></el-dialog>
  <el-dialog v-model="detailOpen" title="采集任务 · 原文与问题追踪" width="min(1060px, 94vw)"><template v-if="detail"><div class="task-detail-heading"><el-tag :type="statusType(detail.status)">{{ statusName(detail.status) }}</el-tag><b>{{ name(detail.source_id) }}</b><span>{{ detail.stage }} · {{ detail.report.processed }}/{{ Math.min(detail.report.discovered,30) }}页</span></div><p class="method-note">{{ detail.report.coverage?.note }}；本次发现 {{ detail.report.discovered }} 页，单次上限30页{{ detail.report.coverage?.limit_reached?'，已达到上限，存在未覆盖页面':'' }}。质量问题可能为缺项或附件待提取，不代表页面全部失败。</p><el-alert v-if="detail.report.error" :title="detail.report.error" type="error" :closable="false" /><div v-for="(issue,i) in detail.report.discovery_errors" :key="i" class="source-error">目录发现失败：{{ issue.url }} · {{ issue.error }}</div><el-table :data="detail.report.pages || []" max-height="420" stripe><el-table-column label="页面 / 证据入口" min-width="300"><template #default="{row}"><a :href="row.url" target="_blank" rel="noopener noreferrer">{{ row.title || row.url }}</a></template></el-table-column><el-table-column label="结果" width="115"><template #default="{row}">{{ statusName(row.status) }}</template></el-table-column><el-table-column prop="version_id" label="版本" width="65" /><el-table-column label="反馈" min-width="230"><template #default="{row}">{{ row.error || (row.quality_details?.length?row.quality_details.map(i=>qualityField(i.field)+'：'+i.reason).join('；'):'校验通过 / 内容未变化') }}</template></el-table-column></el-table><details v-if="detail.report.warnings?.length" class="transport-notes"><summary>网站传输及访问说明（{{ detail.report.warnings.length }}条）</summary><p v-for="(warning,i) in detail.report.warnings" :key="i">{{ warning }}</p></details></template></el-dialog>
</template>
