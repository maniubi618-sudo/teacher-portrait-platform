<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import { useRemote } from '../composables/useRemote'
import { http } from '../api'
import PageState from '../components/PageState.vue'
const auth=useAuth(), filters=useFilters(), form=ref(null),saving=ref(false)
const config=useRemote('/settings'), metrics=useRemote('/metadata/metrics')
watch(config.data,value=>{if(value)form.value=JSON.parse(JSON.stringify(value.config))})
const editable=computed(()=>auth.user.role==='admin'&&!auth.user.school_id&&!auth.user.region_id)
async function save(){saving.value=true;try{await http.put('/settings',form.value);filters.refresh();ElMessage.success('计算口径已更新，旧快照保留以便追溯')}catch(e){ElMessage.error(e.message)}finally{saving.value=false}}
</script>
<template><PageState :error="config.error.value || metrics.error.value" @retry="()=>{config.reload();metrics.reload()}" /><div class="method-note">{{ config.data.value?.notice }} 当前角色{{ editable?'可以修改全局计算参数':'仅可查看计算依据' }}。</div>
<div class="chart-grid"><section class="panel" v-loading="config.loading.value"><div class="panel-heading"><h3>能力评价口径</h3><el-tag>版本 {{ form?.version }}</el-tag></div><el-form v-if="form" label-width="150px" :disabled="!editable"><el-form-item v-for="(dimension,i) in config.data.value.dimensions" :key="dimension" :label="dimension+'权重'"><el-input-number v-model="form.weights[i]" :min="0" :max="1" :step=".05" :precision="2" /></el-form-item><p class="chart-note">四维权重之和必须等于1；缺失维度不会自动分配权重。</p><el-form-item v-for="(label,i) in ['优秀下限','良好下限','基础下限']" :key="label" :label="label"><el-input-number v-model="form.thresholds[i]" :min="0" :max="100" /></el-form-item><el-form-item label="月度有效使用目标"><el-input-number v-model="form.monthly_usage_target" :min="1" :max="10000" /></el-form-item><el-form-item label="六个月培训目标学时"><el-input-number v-model="form.training_hours_target" :min="1" :max="1000" /></el-form-item></el-form></section>
<section class="panel"><div class="panel-heading"><h3>提升路径规则权重</h3><span class="badge">演示规则</span></div><el-form v-if="form" label-width="150px" :disabled="!editable"><el-form-item v-for="(label,i) in ['短板程度','能力与学科匹配','发展阶段适配','预期收益假设','实施可行性']" :key="label" :label="label"><el-input-number v-model="form.recommendation_weights[i]" :min="0" :max="1" :step=".05" :precision="2" /></el-form-item></el-form><p class="chart-note">收益参数仅用于规则排序；难度与时间成本反向进入可行性评分。</p><div class="settings-save"><el-button v-if="editable" type="primary" :loading="saving" @click="save">保存参数并启用新计算版本</el-button></div><el-divider /><h3>高级模型状态</h3><p v-for="(reason,name) in config.data.value?.optional_models" :key="name" class="chart-note"><b>{{ name }}</b>：{{ reason }}</p></section></div>
<section class="panel"><div class="panel-heading"><h3>统计指标与模型说明</h3><span class="muted">数据来源可追溯 · 缺失与零值分开</span></div><div class="formula-box">S = w₁A + w₂F + w₃Q + w₄T</div><ol class="method-list"><li v-for="definition in metrics.data.value?.definitions" :key="definition">{{ definition }}</li></ol><el-alert v-for="limitation in metrics.data.value?.limitations" :key="limitation" :title="limitation" type="info" :closable="false" class="limitation" /></section>
</template>
