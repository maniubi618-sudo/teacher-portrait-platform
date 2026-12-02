<script setup>
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { usePublicQuery } from '../composables/usePublicQuery'
import { download } from '../api'
import { base, fmt, valueAxis } from '../utils/charts'
import ChartCard from './ChartCard.vue'
import PageState from './PageState.vue'
import PublicDigital from './PublicDigital.vue'
const region=ref(''), year=ref(2025), stage=ref('junior'), rankingMetric=ref('teachers')
const metricLabels={teachers:'专任教师数',students:'在校生数',schools:'学校数',student_teacher_ratio:'生师比'}
const statusLabels={
  preliminary:'初步统计数', partly_preliminary:'公报部分数据为初步统计',
  yearbook:'年鉴原表', unspecified:'原文未说明', missing:'缺项', withheld:'原值待核实或口径不同'
}
const sourceLabels={yearbook:'统计年鉴',county_bulletin:'市县公报',bulletin:'统计公报'}
const formatValue=(row)=>row.value==null?'—':fmt(row.value,row.metric==='student_teacher_ratio'?2:0)+' '+row.unit
const params=()=>({ ...(region.value?{region:region.value}:{}), year:year.value, education_stage:stage.value, county_metric:rankingMetric.value })
const {data,loading,error,reload}=usePublicQuery('/public/statistics',params)
const trend=computed(()=>({
  ...base, tooltip:{...base.tooltip,trigger:'axis'}, legend:{bottom:0,textStyle:{fontSize:11}},
  grid:{left:20,right:25,top:35,bottom:42,containLabel:true},
  xAxis:{type:'category',data:data.value?.trend.map(r=>String(r.year)) || [],axisTick:{show:false}},
  yAxis:[{...valueAxis,name:'人数'},{...valueAxis,name:'学校（所）',splitLine:{show:false}}],
  series:[['students','在校生数',0],['teachers','专任教师数',0],['schools','学校数',1]].map(([key,name,axis])=>({
    name,type:'line',yAxisIndex:axis,symbolSize:7,connectNulls:false,data:data.value?.trend.map(row=>row[key]) || []
  }))
}))
const rankingRows = computed(() => data.value?.county_ranking?.items || [])
const ranking = computed(() => {
  const rows = [...rankingRows.value].sort((a,b) => a.value-b.value)
  return {
    ...base, tooltip:{trigger:'axis'}, grid:{left:18,right:30,top:15,bottom:20,containLabel:true},
    xAxis:{...valueAxis,name:rankingMetric.value==='student_teacher_ratio'?'学生/教师':rankingMetric.value==='schools'?'所':'人'},
    yAxis:{type:'category',data:rows.map(row=>row.name),axisTick:{show:false},axisLine:{show:false}},
    series:[{type:'bar',barMaxWidth:15,data:rows.map(row=>row.value),itemStyle:{borderRadius:[0,4,4,0]}}]
  }
})
function selectRegion(event){
  const row = rankingRows.value.find(item=>item.name===event.name)
  if(row) region.value=row.region
}
const count = computed(() => data.value?.coverage.metric_counts?.[data.value.county_metric] || 0)
const source=computed(()=>data.value?.items.find(r=>r.url))
const localTime=s=>s?new Date(s).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai',hour12:false}):'尚未采集'
async function exportData(scope='region',format='xlsx'){
  const title = scope==='counties'?'海南市县统计明细':'官方公开年度统计'
  try {
    await download('/public/exports/statistics',{...params(),scope,format},title+'.'+format)
  } catch(e) { ElMessage.error(e.message) }
}
</script>
<template>
  <div class="public-intro"><div><span class="eyebrow">OFFICIAL PUBLIC DATA</span><h2>全国与海南 · 教育年度统计</h2><p>以官方公报与统计年鉴呈现区域教育背景，保留原始口径与来源证据。</p></div><el-tag type="success" effect="plain">官方公开资料</el-tag></div>
  <PageState :error="error" @retry="reload" />
  <section class="panel public-controls">
    <label>统计地区<el-select :model-value="region || data?.region" @update:model-value="v=>region=v" aria-label="公开统计地区" style="width:190px"><el-option v-for="r in data?.regions || []" :key="r.id" :value="r.id" :label="r.name" /></el-select></label>
    <label>统计年度<el-select v-model="year" aria-label="公开统计年度" style="width:120px"><el-option v-for="y in data?.years || [2025,2024,2023]" :key="y" :label="String(y)+'年'" :value="y" /></el-select></label>
    <label>教育学段<el-radio-group v-model="stage" aria-label="公开统计学段"><el-radio-button value="primary">小学</el-radio-button><el-radio-button value="junior">初中</el-radio-button><el-radio-button value="senior">普通高中</el-radio-button></el-radio-group></label>
    <el-button :disabled="!data || loading || !!error" @click="exportData()">导出统计与来源</el-button><el-button text @click="reload" :loading="loading">刷新</el-button>
  </section>
  <div class="method-note" v-if="data && !data.available_years?.includes(year)">此地区尚未取得{{ year }}年度明示数据；已覆盖年度：{{ data.available_years?.join('、') || '暂无' }}。可切换年度查看，缺项不补零。</div><div class="kpi-grid" v-loading="loading"><article class="kpi-card" v-for="item in data?.items" :key="item.metric"><div class="kpi-top">{{ item.metric_name }}<span class="public-year">{{ year }}</span></div><div class="kpi-value">{{ fmt(item.value,item.metric==='student_teacher_ratio'?2:0) }}<small>{{ item.unit }}</small></div><div class="kpi-bottom">{{ item.value==null?'未取得原文明确值，保留缺项':data.region_name+' · '+data.stage_name }}<span v-if="item.raw_unit?.length>1">原文 {{ item.raw_value }}{{ item.raw_unit==='X:1'?':1':item.raw_unit }}</span></div></article></div>
  <div class="chart-grid public-stat-grid">
    <ChartCard title="教育规模年度趋势" subtitle="同一地区、同一学段；缺项断开，不以零补齐" :option="trend" :height="310" :loading="loading" :empty="!data?.trend.length" />
    <section class="panel source-card"><div class="panel-heading"><h3>原文与统计口径</h3><el-tag size="small" type="info">可追溯</el-tag></div>
      <template v-if="source"><a :href="source.url" target="_blank" rel="noopener noreferrer" class="source-title">{{ source.title }} ↗</a><dl><dt>发布机构</dt><dd>{{ source.source }}</dd><dt>发布日期</dt><dd>{{ source.publication_date || '原文未明确识别' }}</dd><dt>成文/生成日期</dt><dd>{{ source.document_date || '原文未明确识别' }}</dd><dt>采集时间</dt><dd>{{ localTime(source.collected_at) }}</dd><dt>规则 / 原文版本</dt><dd>{{ source.parser_version }} / #{{ source.version_id }}</dd></dl></template><el-empty v-else description="本年度尚未取得可发布的公报" :image-size="60" />
      <div class="method-note">年度是统计归属期，发布日期可能在次年。人数由“万/亿”换算时不增加原始精度；生师比仅引用原文明示值，不自行推算。</div>
    </section>
  </div>
  <section class="panel"><div class="panel-heading"><div><h3>字段证据与质量说明</h3><p>每个值均关联原文版本；“—”表示未知</p></div></div>
    <el-table :data="data?.items || []" stripe><el-table-column prop="metric_name" label="统计指标" width="130" /><el-table-column label="规范值" width="140"><template #default="{row}">{{ fmt(row.value,row.metric==='student_teacher_ratio'?2:0) }} {{ row.unit }}</template></el-table-column><el-table-column label="原值 / 原单位" width="140"><template #default="{row}">{{ row.raw_value || '—' }} {{ row.raw_unit==='X:1'?':1':row.raw_unit }}</template></el-table-column><el-table-column prop="evidence" label="原文证据片段" min-width="240" show-overflow-tooltip /><el-table-column prop="note" label="处理说明" min-width="210" /><el-table-column label="逐字段来源" min-width="200"><template #default="{row}"><a v-if="row.url" :href="row.evidence_url || row.url" target="_blank" rel="noopener noreferrer">{{ sourceLabels[row.source_type] }} · {{ row.source }} · #{{ row.version_id }} ↗</a><div v-for="(other,i) in row.alternative_sources" :key="i" class="chart-note"><a :href="other.url" target="_blank" rel="noopener noreferrer">{{ sourceLabels[other.source_type] }}原值 {{ other.raw_value }}{{ other.raw_unit }} ↗</a></div></template></el-table-column></el-table>
    <div class="method-note" v-if="source?.statistic_status_evidence">
      {{ statusLabels[source.statistic_status] }} · {{ source.statistic_status_evidence }}
    </div>
  </section>
  <section class="panel" v-if="data?.coverage.listed_areas" v-loading="loading">
    <div class="panel-heading">
      <div>
        <h3>海南市县教育统计</h3>
        <p>{{ data.year }} 年 · {{ data.stage_name }} · {{ metricLabels[data.county_metric] }}覆盖 {{ count }} / {{ data.coverage.listed_areas }} 个市县</p>
      </div>
      <el-select v-model="rankingMetric" aria-label="市县统计指标" style="width:150px">
        <el-option v-for="(label,key) in metricLabels" :key="key" :label="label" :value="key" />
      </el-select>
    </div>
    <ChartCard v-if="rankingRows.length" :title="data.county_metric==='student_teacher_ratio'?'市县生师比排名':'市县规模排名'" :option="ranking" @select="selectRegion"
      :height="500" :loading="loading" />
    <p v-else class="method-note">统一排名需同一版本年鉴覆盖全部 {{ data.coverage.listed_areas }} 个市县的对应指标。</p>
    <el-table :data="data.county_details" stripe>
      <el-table-column label="市县" width="110">
        <template #default="{row}">
          <el-button text type="primary" @click="region=row.region">{{ row.name }}</el-button>
        </template>
      </el-table-column>
      <el-table-column label="统计值" width="140">
        <template #default="{row}">{{ formatValue(row) }}</template>
      </el-table-column>
      <el-table-column label="统计状态" min-width="185">
        <template #default="{row}">
          {{ statusLabels[row.statistic_status] }}
        </template>
      </el-table-column>
      <el-table-column label="来源与口径" min-width="300">
        <template #default="{row}">
          <a v-if="row.url" :href="row.evidence_url || row.url" target="_blank" rel="noopener noreferrer">
            {{ sourceLabels[row.source_type] }} · {{ row.source }} ↗
          </a>
          <div class="chart-note">{{ row.note }}<span v-if="row.statistic_status==='withheld'"> · 原文 {{ row.raw_value }}{{ row.raw_unit }}</span></div>
        </template>
      </el-table-column>
    </el-table>
    <div class="public-controls">
      <el-button :disabled="loading || !!error" @click="exportData('counties')">导出市县明细 XLSX</el-button>
      <el-button text :disabled="loading || !!error" @click="exportData('counties','csv')">导出 CSV</el-button>
    </div>
  </section>
  <PublicDigital /><div class="method-note">{{ data?.notice }} 此视图使用独立的年度筛选，不受教师教龄、学科、学校或演示月份影响。</div>
</template>
