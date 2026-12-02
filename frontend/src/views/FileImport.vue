<script setup>
import { ref } from 'vue'
import { ElMessage } from 'element-plus'
import { useRemote } from '../composables/useRemote'
import { useFilters } from '../stores/filters'
import { http, download } from '../api'
import PageState from '../components/PageState.vue'
import ChartCard from '../components/ChartCard.vue'
import { base, fmt } from '../utils/charts'
import { computed } from 'vue'
const filters=useFilters(), quality=useRemote('/quality'), kind=ref('teachers'), file=ref(null), preview=ref(null), uploading=ref(false), committing=ref(false), types=ref([])
http.get('/import-types').then(v=>types.value=v).catch(e=>ElMessage.error(e.message))
async function upload() {
  if(!file.value) return ElMessage.warning('请先选择CSV或XLSX文件')
  uploading.value=true;preview.value=null
  const form=new FormData();form.append('file',file.value);form.append('kind',kind.value)
  try {preview.value=await http.post('/imports',form);ElMessage.success('文件校验完成，请检查结果后确认入库')}catch(e){ElMessage.error(e.message)}finally{uploading.value=false}
}
async function commit() {
  committing.value=true
  try {preview.value=await http.post('/imports/'+preview.value.id+'/commit');filters.refresh();filters.options=await http.get('/filters');ElMessage.success('导入完成，本次写入 '+preview.value.report.committed+' 行')}catch(e){ElMessage.error(e.message)}finally{committing.value=false}
}
async function template(format) {try{await download('/templates/'+kind.value,{format},'导入模板_'+kind.value+'.'+format)}catch(e){ElMessage.error(e.message)}}
async function exportQuality() {try{await download('/exports/quality',{},'数据质量报告.xlsx')}catch(e){ElMessage.error(e.message)}}
const stateName=s=>({accepted:'有效',repaired:'已治理',duplicate:'重复跳过',rejected:'拒绝',preview:'待确认',committed:'已入库'}[s]||s)
const qualityChart=computed(()=>({...base,legend:{bottom:0,textStyle:{fontSize:10}},series:[{type:'pie',radius:['42%','66%'],center:['50%','43%'],label:{show:false},data:['accepted','repaired','duplicate','rejected'].map(state=>({name:stateName(state),value:quality.data.value?.totals[state] || 0}))}]}))
</script>
<template><PageState :error="quality.error.value" @retry="quality.reload" /><div class="kpi-grid"><article class="kpi-card" v-for="(label,key) in {total:'原始数据行',repaired:'治理问题行',duplicate:'重复记录',issues:'质量问题条目'}" :key="key"><div class="kpi-top">{{ label }}</div><div class="kpi-value">{{ fmt(quality.data.value?.totals[key],0) }}<small>条</small></div><div class="kpi-bottom">当前权限内原始数据与上传批次</div></article></div>
<div class="chart-grid dashboard-top"><section class="panel"><div class="panel-heading"><div><h3>标准化文件接入</h3><p>上传 → 原始留存 → 逐行校验 → 确认入库 → 指标重算</p></div><el-tag type="info">CSV / XLSX</el-tag></div><el-form label-width="90px"><el-form-item label="数据来源"><el-select v-model="kind" @change="preview=null"><el-option v-for="type in types" :key="type.id" :label="type.name" :value="type.id" /></el-select></el-form-item><el-form-item label="导入文件"><input type="file" accept=".csv,.xlsx" @change="e=>{file=e.target.files[0];preview=null}" /></el-form-item><el-form-item><el-button type="primary" :loading="uploading" @click="upload">上传并校验</el-button><el-button @click="template('xlsx')">Excel模板</el-button><el-button @click="template('csv')">CSV模板</el-button></el-form-item></el-form><div class="method-note">单文件不超过20MB、50000行。教师编号、学校编号和学科编号须与系统一致。重复档案或日志会跳过，不覆盖原记录；不完整观测不能用零代替。四类工具来源均完整时才计算工具使用频率。</div><div class="chart-note">六类业务源：智能批阅、智慧课堂、在线教研、数字资源、问卷、培训；另提供教师基础资料与AI场景模板。</div></section>
<ChartCard title="原始数据治理状态" subtitle="按权限统计；预览批次不会改变业务事实" :option="qualityChart" :height="280" :loading="quality.loading.value" /></div>
<section class="panel" v-if="preview"><div class="panel-heading"><div><h3>导入校验预览 · {{ preview.filename }}</h3><p>共 {{ preview.report.total }} 行；有效 {{ preview.report.accepted }}；修复 {{ preview.report.repaired }}；重复 {{ preview.report.duplicate }}；拒绝 {{ preview.report.rejected }}</p></div><el-button type="primary" :disabled="preview.status==='committed'||!(preview.report.accepted+preview.report.repaired)" :loading="committing" @click="commit">{{ preview.status==='committed'?'已完成入库':'确认导入有效行' }}</el-button></div><el-table :data="preview.rows" max-height="360" stripe><el-table-column prop="row" label="文件行号" width="90" /><el-table-column label="状态" width="100"><template #default="{row}"><el-tag :type="row.state==='rejected'?'danger':row.state==='duplicate'?'warning':'success'" size="small">{{ stateName(row.state) }}</el-tag></template></el-table-column><el-table-column label="数据内容" min-width="300"><template #default="{row}"><span class="json-preview">{{ JSON.stringify(row.data) }}</span></template></el-table-column><el-table-column label="校验反馈" min-width="220"><template #default="{row}">{{ row.issues.map(i=>i.field+'：'+i.reason).join('；') || '字段校验通过' }}</template></el-table-column></el-table><p class="chart-note">最多显示前100行；完整原始行与问题保存在数据库，可通过质量报告追溯。</p></section>
<section class="panel"><div class="panel-heading"><div><h3>数据接入与治理批次</h3><p>{{ quality.data.value?.notice }}</p></div><el-button @click="exportQuality">导出质量报告</el-button></div><el-table :data="quality.data.value?.batches || []" stripe><el-table-column prop="filename" label="文件 / 数据集" min-width="260" show-overflow-tooltip /><el-table-column prop="kind" label="数据来源" min-width="140" /><el-table-column label="状态" width="100"><template #default="{row}">{{ stateName(row.status) }}</template></el-table-column><el-table-column prop="rows" label="原始行数" /><el-table-column prop="repaired" label="治理行数" /><el-table-column prop="duplicate" label="重复行数" /><el-table-column prop="rejected" label="拒绝行数" /><el-table-column prop="created_at" label="批次时间（UTC）" width="190" /></el-table></section>
<section class="panel"><div class="panel-heading"><h3>数据质量问题示例</h3><span class="muted">最多展示100条问题行</span></div><el-table :data="quality.data.value?.problems || []" max-height="300" stripe><el-table-column prop="batch" label="来源批次" min-width="240" /><el-table-column prop="row" label="行号" width="90" /><el-table-column label="问题与治理方式" min-width="350"><template #default="{row}">{{ row.issues.map(i=>i.field+'：'+i.reason).join('；') }}</template></el-table-column></el-table></section>
</template>
