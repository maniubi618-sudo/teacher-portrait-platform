<script setup>
import { computed, ref } from 'vue'
import { useRemote } from '../composables/useRemote'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import { ElMessage } from 'element-plus'
import { download } from '../api'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import { base, bars, dimensions, fmt } from '../utils/charts'
const auth=useAuth(), filters=useFilters(), level=ref(auth.user.role==='teacher'?'teacher':'school')
const {data,loading,error,reload}=useRemote('/development-index',()=>({level:level.value}))
const tree=computed(()=>({...base,tooltip:{...base.tooltip,formatter:p=>p.name+'<br>发展指数：'+fmt(p.value)+'<br>有效教师：'+p.data.count+'人'},series:[{type:'treemap',roam:false,nodeClick:false,breadcrumb:{show:false},left:4,right:4,top:4,bottom:4,label:{show:true,formatter:p=>p.name+'\n'+fmt(p.value),fontSize:13,lineHeight:26,overflow:'truncate'},itemStyle:{borderColor:'#fff',borderWidth:4,gapWidth:4,borderRadius:5},data:data.value?.items || []}]}))
const weights=computed(()=>bars(dimensions.map((name,i)=>({name,value:data.value?.method.weights?.[i]*100})),'value'))
const ranked=computed(()=>[...(data.value?.items || [])].sort((a,b)=>b.value-a.value))
async function exportData(){try{await download('/exports/index',{...filters.query,level:level.value},'综合发展指数_模拟演示.xlsx')}catch(e){ElMessage.error(e.message)}}
</script>
<template><PageState :error="error" @retry="reload" /><div class="section-toolbar"><div class="selection-row"><span>展示层级</span><el-radio-group v-model="level"><el-radio-button value="province">省份</el-radio-button><el-radio-button value="city">城市</el-radio-button><el-radio-button value="district">区县</el-radio-button><el-radio-button value="school">学校</el-radio-button><el-radio-button v-if="auth.user.role!=='authority'" label="teacher">教师</el-radio-button></el-radio-group></div><el-button @click="exportData">导出指数结果</el-button></div>
<div class="method-note">综合发展指数由熵权法计算，与设定权重的能力评价得分含义不同。学校和地区展示同一参照样本教师指数的均值；指数为零的对象在树图中没有面积，可在明细表查看。</div>
<el-alert v-if="data?.method.status==='unavailable'" :title="data.method.reason" type="info" :closable="false" />
<div class="chart-grid dashboard-top"><ChartCard title="综合数字化发展指数 · 矩形树图" :subtitle="'完整参照样本 '+(data?.method.reference_count || 0)+' 人，排除缺失 '+(data?.excluded_count || 0)+' 人'" :option="tree" :height="400" :loading="loading" :empty="!data?.items.length" /><ChartCard title="数据驱动的指标权重" subtitle="离散程度决定熵权，不代表教育重要性" :option="weights" :height="400" :loading="loading" :empty="!data?.method.weights" /></div>
<div class="chart-grid"><section class="panel"><div class="panel-heading"><h3>熵权法计算过程</h3><span class="badge">四项均为正向指标</span></div><el-steps :active="4" simple><el-step title="归一化" /><el-step title="熵值" /><el-step title="差异系数" /><el-step title="权重合成" /></el-steps><el-table :data="dimensions.map((name,i)=>({name,i}))" stripe style="margin-top:20px"><el-table-column prop="name" label="指标" min-width="140" /><el-table-column label="熵值 e"><template #default="{row}">{{ fmt(data?.method.entropy?.[row.i],4) }}</template></el-table-column><el-table-column label="差异 d"><template #default="{row}">{{ fmt(data?.method.divergence?.[row.i],4) }}</template></el-table-column><el-table-column label="权重"><template #default="{row}">{{ fmt(data?.method.weights?.[row.i]*100,2) }}%</template></el-table-column></el-table><p class="chart-note">常量列权重为零；约定 0 ln 0 = 0；全常量时不生成排名。</p></section>
<section class="panel"><div class="panel-heading"><h3>发展指数明细</h3><span class="muted">由高到低</span></div><el-table :data="ranked" max-height="330" stripe><el-table-column prop="name" label="比较对象" min-width="210" show-overflow-tooltip /><el-table-column label="发展指数"><template #default="{row}"><b class="score-text">{{ fmt(row.value) }}</b></template></el-table-column><el-table-column prop="count" label="有效人数" /></el-table></section></div>
</template>
