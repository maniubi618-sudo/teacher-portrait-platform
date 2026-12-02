<script setup>
import { usePublicQuery } from '../composables/usePublicQuery'
import { download } from '../api'
import { ElMessage } from 'element-plus'
import PageState from './PageState.vue'
const {data,loading,error,reload}=usePublicQuery('/public/digital-indicators')
async function exportData(){try{await download('/public/exports/digital',{},'公开数字化背景指标.xlsx')}catch(e){ElMessage.error(e.message)}}
</script>
<template><section class="panel" v-loading="loading"><div class="panel-heading"><div><span class="eyebrow">DIGITAL EDUCATION CONTEXT</span><h3>全国与海南 · 数字教育背景指标</h3><p>逐项保留统计时期与限定词，累计人次、人数与点击量分别展示</p></div><el-button @click="exportData">导出指标与来源</el-button></div><PageState :error="error" :empty="!loading && data && !data.items.length" @retry="reload" /><el-table :data="data?.items || []" stripe><el-table-column prop="name" label="指标" min-width="180" /><el-table-column label="原口径数值" min-width="175"><template #default="{row}"><b>{{ row.qualifier==='原文值'?'':row.qualifier }}{{ row.value.toLocaleString('zh-CN') }}</b> {{ row.unit }}</template></el-table-column><el-table-column prop="period" label="统计时期" min-width="200" /><el-table-column label="出处与证据" min-width="260"><template #default="{row}"><a :href="row.url" target="_blank" rel="noopener noreferrer">{{ row.title }} ↗</a><div class="chart-note">{{ row.evidence }}</div></template></el-table-column></el-table><div class="method-note">{{ data?.notice }}</div></section></template>
