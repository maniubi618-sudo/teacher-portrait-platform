<script setup>
import { computed } from 'vue'
import { useFilters } from '../stores/filters'
const store = useFilters()
const dateRange = computed({
  get: () => [store.values.start_date.slice(0,7)+'-01',store.values.end_date.slice(0,7)+'-01'],
  set: v => { if (!v) return; const [y,m] = v[1].split('-').map(Number); store.patch({ start_date: v[0], end_date: v[1].slice(0,7)+'-'+new Date(y,m,0).getDate() }) }
})
function regional(key,value) {
  const patch = { [key]: value, school_id: '' }
  if (key === 'province') Object.assign(patch,{ city: '', district: '' })
  if (key === 'city') patch.district = ''
  store.patch(patch)
}
const cityOptions = computed(() => {
  const ids = new Set(store.options?.school_regions.filter(r=>!store.values.province || r.province===store.values.province).map(r=>r.city))
  return store.options?.cities.filter(x=>ids.has(x.id)) || []
})
const districtOptions = computed(() => {
  const ids = new Set(store.options?.school_regions.filter(r=>(!store.values.province || r.province===store.values.province)&&(!store.values.city || r.city===store.values.city)).map(r=>r.district))
  return store.options?.districts.filter(x=>ids.has(x.id)) || []
})
const schoolOptions = computed(() => {
  const ids = new Set(store.options?.school_regions.filter(r=>(!store.values.province || r.province===store.values.province)&&(!store.values.city || r.city===store.values.city)&&(!store.values.district || r.district===store.values.district)).map(r=>r.school_id))
  return store.options?.schools.filter(x=>ids.has(x.id)) || []
})
</script>
<template><section class="filter-bar" v-if="store.options">
  <span class="filter-label">数据筛选</span>
  <el-select :model-value="store.values.province" clearable placeholder="全部省份" @update:model-value="regional('province',$event)"><el-option v-for="o in store.options.provinces" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select :model-value="store.values.city" clearable placeholder="全部城市" @update:model-value="regional('city',$event)"><el-option v-for="o in cityOptions" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select :model-value="store.values.district" clearable placeholder="全部区县" @update:model-value="regional('district',$event)"><el-option v-for="o in districtOptions" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select v-model="store.values.school_id" clearable filterable placeholder="全部学校" class="school-select"><el-option v-for="o in schoolOptions" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select v-model="store.values.subject_id" clearable placeholder="全部学科"><el-option v-for="o in store.options.subjects" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select v-model="store.values.grade" clearable placeholder="全部年级"><el-option v-for="o in store.options.grades" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <el-select v-model="store.values.stage" clearable placeholder="发展阶段"><el-option v-for="o in store.options.stages" :key="o.id" :label="o.name" :value="o.id" /></el-select>
  <div class="years-range"><el-input v-model="store.values.years_min" type="number" min="0" max="50" placeholder="教龄下限" /><span>—</span><el-input v-model="store.values.years_max" type="number" min="0" max="50" placeholder="上限" /></div>
  <el-date-picker v-model="dateRange" type="monthrange" value-format="YYYY-MM-DD" format="YYYY-MM" range-separator="至" start-placeholder="开始月份" end-placeholder="结束月份" :clearable="false" />
  <el-button text type="primary" @click="store.reset()">重置筛选</el-button><span class="filter-note">按整月统计</span>
</section></template>
