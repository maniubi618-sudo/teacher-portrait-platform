<script setup>
import { ref, computed, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import { useRemote } from '../composables/useRemote'
import { http, download } from '../api'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import PublicResources from '../components/PublicResources.vue'
import { base, dimensions, fmt, radar } from '../utils/charts'
const auth=useAuth(), filters=useFilters(), route=useRoute()
const feedback=ref(null)
const selected=ref(auth.user.teacher_id || Number(route.query.teacher) || null), surveyOpen=ref(false), submitting=ref(false), surveyDate=ref(filters.values.end_date), answers=ref(Array(8).fill(3)), search=ref('')
watch(() => JSON.stringify(Object.fromEntries(Object.entries(filters.query).filter(([key]) => !['start_date','end_date'].includes(key)))), () => { selected.value=auth.user.teacher_id || null; search.value='' })
const list=useRemote('/teachers',()=>({page_size:100,search:search.value}))
watch(list.data,value=>{ if(!selected.value && value?.items.length) selected.value=value.items[0].id })
const result=useRemote(computed(()=>selected.value?'/teachers/'+selected.value+'/recommendations':null))
const teacherOptions=computed(()=>{ const rows=list.data.value?.items || []; const own=result.data.value?.teacher; return own && !rows.some(t=>t.id===own.id)?[own,...rows]:rows })
const publicDimension=computed(()=>{const gap=[...(result.data.value?.gaps || [])].sort((a,b)=>b.gap-a.gap)[0];return gap?dimensions.indexOf(gap.dimension):null})
const editable=computed(()=>['teacher','admin'].includes(auth.user.role))
const questions=['我能依据教学目标选择合适的数字化工具','我能设计数字资源支持的学习活动','我能在使用AI内容前进行事实核验与教学适配','我能在课堂中组织数字化互动与反馈','我能利用学习数据改进教学评价','我能保护学生隐私并规范使用数字资源','我能处理常见数字教学工具使用问题','我能反思数字化教学成效并持续改进']
const chart=computed(()=>{
  const gaps=result.data.value?.gaps.filter(g=>g.score!=null).sort((a,b)=>b.gap-a.gap) || []
  const nodes=[
    {name:'当前能力状态',detail:result.data.value?fmt(result.data.value.teacher.score)+'分 · '+result.data.value.teacher.level:''},
    {name:'短板识别',detail:gaps[0]?.dimension || '优先补齐测评'},
    {name:'培训与实践',detail:result.data.value?.paths[0]?.title || '待生成推荐'},
    {name:'阶段性目标',detail:result.data.value?.paths[0]?.goal.slice(0,12) || '形成可执行计划'},
    {name:'复测与反馈',detail:'实际记录更新诊断'}]
  return {...base,tooltip:{show:false},series:[{type:'graph',layout:'none',roam:false,symbol:'roundRect',symbolSize:[145,62],edgeSymbol:['none','arrow'],edgeSymbolSize:8,label:{show:true,fontSize:11,color:'#fff',formatter:p=>p.name+'\n'+p.data.detail,lineHeight:21},data:nodes.map((n,i)=>({...n,x:i*220,y:0,itemStyle:{color:base.color[i%5]}})),links:nodes.slice(0,-1).map((n,i)=>({source:i,target:i+1})),lineStyle:{color:'#bccde2',width:2,curveness:0},left:80,right:80,top:70,bottom:70}]}
})
async function update(task,status) {
  try { await http.patch('/tasks/'+task.id,{status,note:task.note});task.status=status;ElMessage.success('任务状态已保存；能力得分以实际观测为依据') } catch(e) { ElMessage.error(e.message) }
}
async function submit() {
  submitting.value=true
  try { const value=await http.post('/questionnaires',{teacher_id:selected.value,assessment_date:surveyDate.value,answers:answers.value},{params:filters.query});feedback.value=value;surveyOpen.value=false;filters.refresh();ElMessage.success(value.message) } catch(e) {ElMessage.error(e.message)} finally {submitting.value=false}
}
async function exportPath() {try {await download('/exports/paths',{...filters.query,teacher_id:selected.value},'提升路径_模拟演示.xlsx')} catch(e) {ElMessage.error(e.message)}}
</script>
<template><PageState :error="result.error.value" @retry="result.reload" /><div class="section-toolbar"><div class="selection-row"><span>发展对象</span><el-select v-model="selected" filterable remote :remote-method="q=>search=q" style="width:300px"><el-option v-for="t in teacherOptions" :key="t.id" :label="t.name+' · '+t.subject" :value="t.id" /></el-select></div><div><el-button @click="exportPath" :disabled="!selected">导出提升路径</el-button><el-button v-if="editable" type="primary" :disabled="!selected" @click="surveyOpen=true">填写复测问卷</el-button></div></div>
  <div v-if="result.data.value?.missing_dimensions.length" class="method-note">以下维度缺少数据，请先补齐：{{ result.data.value.missing_dimensions.join('、') }}。缺失维度不生成虚构的提升评分。</div>
  <div class="diagnosis-grid"><article v-for="gap in result.data.value?.gaps" :key="gap.dimension" class="panel dimension-card"><span>{{ gap.dimension }}</span><strong>{{ fmt(gap.score) }}<small>/ 100</small></strong><p>演示目标 {{ gap.target }} 分 · 差距 {{ fmt(gap.gap) }} 分</p></article></div>
  <ChartCard title="诊断—反馈—改进：个性化发展路径" subtitle="目标是规则建议，实际改善需后续测评验证" :option="chart" :height="210" :loading="result.loading.value" />
  <div class="section-heading"><div><h2>推荐提升措施</h2><p>结合能力短板、发展阶段、学科、课程完成情况与实施成本排序</p></div><span class="badge">规则推荐 · 可解释</span></div>
  <el-empty v-if="result.data.value && !result.data.value.paths.length" description="暂无适配措施；请补齐指标或检查已完成课程" />
  <div class="path-grid"><section class="panel path-card" v-for="(path,index) in result.data.value?.paths" :key="path.id"><div class="path-heading"><span class="path-number">{{ String(index+1).padStart(2,'0') }}</span><div><el-tag size="small" effect="plain">{{ path.dimension_name }}</el-tag><h3>{{ path.title }}</h3></div><div class="priority"><strong>{{ fmt(path.priority,0) }}</strong><span>推荐优先级</span></div></div>
    <div class="path-meta"><span>{{ path.hours }} 学时</span><span>难度 {{ path.difficulty }} / 5</span><span>收益规则参数 {{ fmt(path.expected_benefit,2) }}</span></div><p class="path-reason">{{ path.reason }}</p><div class="path-goal"><b>预期方向</b>{{ path.goal }}<br><b>所需资源</b>{{ path.resources }}</div>
    <div class="task-list"><article v-for="task in path.tasks" :key="task.id"><span class="phase-dot" :class="task.status"></span><div class="task-content"><b>阶段 {{ task.phase+1 }} · {{ task.title }}</b><el-input v-if="editable" v-model="task.note" placeholder="记录学习或教学实践反馈" maxlength="500" size="small" /><span v-else class="muted">{{ task.note || '暂无学习记录' }}</span></div><el-button v-if="editable" link type="primary" @click="update(task,task.status)">保存记录</el-button><el-select :model-value="task.status" :disabled="!editable" @update:model-value="value=>update(task,value)" style="width:108px"><el-option label="未开始" value="pending" /><el-option label="进行中" value="in_progress" /><el-option label="已完成" value="completed" /></el-select></article></div>
    <div class="chart-note">修改记录后，点击保存记录或变更状态。</div></section></div>
  <ChartCard v-if="feedback" title="本次复测反馈" subtitle="仅自评维度来自新问卷；其他维度没有自动增加" :option="radar([{name:'提交前',value:feedback.before},{name:'提交后',value:feedback.after}],dimensions)" :height="300" />
  <div class="method-note">{{ result.data.value?.note }}</div>
  <PublicResources v-if="result.data.value?.teacher.id===selected" :dimension="publicDimension" :teacher-id="selected" eligible />
  <el-dialog v-model="surveyOpen" title="数字化教学能力自评 · 复测反馈" width="740px"><div class="method-note">此问卷仅影响“教学能力自评”维度。五级量表与题目为演示设计，未经信效度实证验证。</div><el-form label-position="top"><el-form-item label="测评日期"><el-date-picker v-model="surveyDate" value-format="YYYY-MM-DD" :clearable="false" /></el-form-item><div v-for="(question,i) in questions" :key="question" class="survey-question"><p>{{ i+1 }}. {{ question }}</p><el-radio-group v-model="answers[i]"><el-radio v-for="v in [1,2,3,4,5]" :key="v" :value="v">{{ ['很不符合','不太符合','一般','比较符合','非常符合'][v-1] }}</el-radio></el-radio-group></div></el-form><template #footer><el-button @click="surveyOpen=false">取消</el-button><el-button type="primary" :loading="submitting" @click="submit">提交复测并更新诊断</el-button></template></el-dialog>
</template>
