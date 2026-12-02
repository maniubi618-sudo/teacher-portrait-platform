<script setup>
import { ref, watch, onBeforeUnmount } from 'vue'
import { useFilters } from '../stores/filters'
import PrivateRegions from './PrivateRegions.vue'
import PublicStatistics from '../components/PublicStatistics.vue'
const mode=ref('private'), filters=useFilters()
watch(mode,v=>filters.publicMode=v==='public')
onBeforeUnmount(()=>filters.publicMode=false)
</script>
<template><el-tabs v-model="mode" class="data-tabs"><el-tab-pane name="private" label="教师能力比较 · 模拟数据"><PrivateRegions v-if="mode==='private'" /></el-tab-pane><el-tab-pane name="public" label="教育年度统计 · 官方公开资料"><PublicStatistics v-if="mode==='public'" /></el-tab-pane></el-tabs></template>
