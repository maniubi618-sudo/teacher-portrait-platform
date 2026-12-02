<script setup>
import { computed } from 'vue'
import { useRemote } from '../composables/useRemote'
import { useFilters } from '../stores/filters'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import { base, bars, grid, valueAxis, radar, dimensions, fmt } from '../utils/charts'
const filters = useFilters()
const { data, loading, error, reload } = useRemote('/dashboard')
const cards = computed(() => {
  const k = data.value?.kpis || {}
  return [
    { label: '教师总人数', value: fmt(k.teachers,0), unit: '人', sub: '当前权限与筛选范围', type: 'blue', symbol: 'T', delta: null },
    { label: '数字化能力平均分', value: fmt(k.average_score), unit: '分', sub: '四维完整教师加权评价', type: 'cyan', symbol: 'A', delta: data.value?.changes.score },
    { label: 'AI工具应用覆盖率', value: fmt(k.ai_rate), unit: '%', sub: '完整观测教师中有AI应用', type: 'purple', symbol: 'AI', delta: data.value?.changes.ai_rate },
    { label: '数字化培训参与率', value: fmt(k.training_rate), unit: '%', sub: '培训源完整观测教师中参与占比', type: 'amber', symbol: 'PD', delta: null }
  ]
})
const trend = computed(() => ({
  ...base, tooltip: { ...base.tooltip, trigger: 'axis' }, legend: { top: 0, right: 10, icon: 'circle', textStyle: { color: '#8190a4', fontSize: 11 } },
  grid: { ...grid, top: 44 }, xAxis: { type: 'category', data: data.value?.trend.map(r=>r.month), boundaryGap: false, axisLine: { lineStyle: { color: '#e7edf5' } }, axisTick: { show: false } },
  yAxis: { ...valueAxis, min: 0, max: 100 },
  series: [
    { name: '能力评价均分', type: 'line', data: data.value?.trend.map(r=>r.score), smooth: true, symbolSize: 7, lineStyle: { width: 3 }, areaStyle: { color: '#3276ef', opacity: .08 } },
    { name: 'AI应用覆盖率', type: 'line', data: data.value?.trend.map(r=>r.ai_rate), smooth: true, symbolSize: 5, lineStyle: { width: 2, type: 'dashed' } }
  ]
}))
const levels = computed(() => ({
  ...base, legend: { orient: 'vertical', right: 0, top: 'center', icon: 'circle', textStyle: { fontSize: 11, color: '#75859d' } },
  series: [{ type: 'pie', radius: ['51%','72%'], center: ['36%','50%'], avoidLabelOverlap: true, label: { show: false }, itemStyle: { borderColor: '#fff', borderWidth: 4, borderRadius: 5 }, data: data.value?.levels }]
}))
const regions = computed(() => bars(data.value?.regions || [],'score',true))
const subjects = computed(() => bars(data.value?.subjects || [],'value'))
const profile = computed(() => radar([{ name: '当前范围均值', value: data.value?.features }],dimensions))
function regionSelect(e) { const region = data.value.regions.find(r=>r.name===e.name); if(region) filters.patch({ province: region.id, city: '', district: '', school_id: '' }) }
</script>
<template><PageState :error="error" @retry="reload" />
  <div class="kpi-grid"><article v-for="card in cards" :key="card.label" class="kpi-card" :class="card.type" v-loading="loading"><div class="kpi-top"><span>{{ card.label }}</span><i>{{ card.symbol }}</i></div><div class="kpi-value">{{ card.value }}<small>{{ card.unit }}</small></div><div class="kpi-bottom"><span>{{ card.sub }}</span><b v-if="card.delta!=null" :class="{ negative:card.delta<0 }">{{ card.delta>=0?'+':'' }}{{ fmt(card.delta) }}<small> 较上月</small></b></div></article></div>
  <div class="quality-strip"><span class="status-dot"></span><b>数据观测与质量</b><span>有效评价 {{ fmt(data?.kpis.valid_count,0) }} / {{ fmt(data?.kpis.teachers,0) }} 人</span><span>四维数据覆盖率 {{ fmt(data?.kpis.coverage) }}%</span><span class="muted">缺失保持为空，不作为零分参与评价</span></div>
  <div class="chart-grid dashboard-top">
    <ChartCard title="数字化能力发展趋势" subtitle="月度独立计算 · 当前筛选范围" :option="trend" :loading="loading" :empty="!data?.trend.length" :height="290" />
    <ChartCard title="能力等级分布" subtitle="按设定权重计算，包含数据待补齐群体" :option="levels" :loading="loading" :empty="!data?.levels.length" :height="290"><div class="chart-note">等级阈值与评价权重可在系统设置查看</div></ChartCard>
  </div>
  <div class="chart-grid three">
    <ChartCard title="区域能力对比" subtitle="点击柱形可进一步筛选省份" :option="regions" :loading="loading" :empty="!data?.regions.length" :height="265" @select="regionSelect" />
    <ChartCard title="任教学科分布" subtitle="当前范围教师人数" :option="subjects" :loading="loading" :empty="!data?.subjects.length" :height="265" @select="e=>{ const o=filters.options?.subjects.find(s=>s.name===e.name); if(o) filters.patch({subject_id:o.id}) }" />
    <ChartCard title="四维能力概览" subtitle="各维度按有效样本分别计算均值" :option="profile" :loading="loading" :height="265" :empty="!data?.kpis.teachers" />
  </div>
</template>
