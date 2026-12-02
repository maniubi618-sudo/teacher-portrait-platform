<script setup>
import { ref, computed, watch, onBeforeUnmount } from 'vue'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import FileImport from './FileImport.vue'
import PublicCollection from '../components/PublicCollection.vue'
import PublicResources from '../components/PublicResources.vue'
import OpenResearch from '../components/OpenResearch.vue'
const auth=useAuth(),filters=useFilters(),tab=ref('files')
const globalAdmin=computed(()=>auth.user?.role==='admin' && !auth.user?.school_id && !auth.user?.region_id)
watch(tab,v=>filters.publicMode=v!=='files')
onBeforeUnmount(()=>filters.publicMode=false)
</script>
<template><el-tabs v-model="tab" class="data-tabs"><el-tab-pane label="文件导入与治理" name="files"><FileImport v-if="tab==='files'" /></el-tab-pane><template v-if="globalAdmin"><el-tab-pane label="公开采集" name="sources" /><el-tab-pane label="定时计划" name="schedules" /><el-tab-pane label="任务记录" name="runs" /></template><el-tab-pane label="公开资料" name="resources"><PublicResources v-if="tab==='resources'" /></el-tab-pane><el-tab-pane label="科研开放样本" name="research"><OpenResearch v-if="tab==='research'" /></el-tab-pane></el-tabs><PublicCollection v-if="globalAdmin && ['sources','schedules','runs'].includes(tab)" :view="tab" @view-runs="tab='runs'" /></template>
