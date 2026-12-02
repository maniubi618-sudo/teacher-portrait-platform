<script setup>
import { ref, computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import { useRemote } from '../composables/useRemote'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import { base, radar, bars, dimensions, fmt } from '../utils/charts'
const filters=useFilters()
const auth=useAuth(), route=useRoute(), router=useRouter()
const selected=ref(auth.user.teacher_id || Number(route.query.teacher) || null), search=ref('')
const canDetail=auth.user.role!=='authority'
watch(() => JSON.stringify(Object.fromEntries(Object.entries(filters.query).filter(([key]) => !['start_date','end_date'].includes(key)))), () => { selected.value=auth.user.teacher_id || null; search.value='' })
const list=useRemote(computed(()=>canDetail?'/teachers':null),()=>({page_size:100,search:search.value}))
watch(list.data,value=>{ if(value?.items.length && !selected.value) selected.value=value.items[0].id })
const profile=useRemote(computed(()=>canDetail && selected.value?'/portraits/'+selected.value:null))
const clusters=useRemote('/clusters')
const teacherOptions=computed(()=>{ const rows=list.data.value?.items || []; const own=profile.data.value?.teacher; return own && !rows.some(t=>t.id===own.id)?[own,...rows]:rows })
const chart=computed(()=>radar([{name:'个人能力',value:profile.data.value?.teacher.features},{name:'同校均值',value:profile.data.value?.benchmark}],dimensions))
const distribution=computed(()=>({ ...base, legend:{bottom:0,textStyle:{fontSize:10}},series:[{type:'pie',radius:['43%','68%'],center:['50%','43%'],label:{show:false},data:clusters.data.value?.groups?.map(g=>({name:g.name,value:g.count}))}] }))
const centers=computed(()=>({ ...base, tooltip:{...base.tooltip,trigger:'axis'}, legend:{bottom:0,textStyle:{fontSize:10}}, grid:{left:30,right:10,top:20,bottom:70,containLabel:true},xAxis:{type:'category',data:dimensions,axisLabel:{fontSize:10}},yAxis:{type:'value',max:100,splitLine:{lineStyle:{color:'#eef2f7'}}},series:clusters.data.value?.groups?.map(g=>({name:g.name,type:'bar',data:g.center,barMaxWidth:20})) || [] }))
</script>
<template>
  <PageState :error="profile.error.value || clusters.error.value" @retry="()=>{profile.reload();clusters.reload()}" />
  <template v-if="canDetail">
    <div class="selection-row"><span>选择教师</span><el-select v-model="selected" filterable remote :remote-method="q=>search=q" :loading="list.loading.value" style="width:320px"><el-option v-for="teacher in teacherOptions" :key="teacher.id" :value="teacher.id" :label="teacher.name+' · '+teacher.subject" /></el-select><span class="muted">仅展示当前权限范围内的教师</span></div>
    <div class="portrait-layout" v-if="profile.data.value">
      <section class="panel profile-card"><div class="large-avatar">{{ profile.data.value.teacher.name.slice(-2) }}</div><h2>{{ profile.data.value.teacher.name }}</h2><p>{{ profile.data.value.teacher.code }} <span class="badge">演示</span></p><div class="profile-score">{{ fmt(profile.data.value.teacher.score) }}<small>综合能力得分</small></div><el-tag>{{ profile.data.value.teacher.level }}</el-tag><dl><dt>所属学校</dt><dd>{{ profile.data.value.teacher.school }}</dd><dt>任教学科 / 年级</dt><dd>{{ profile.data.value.teacher.subject }} / {{ profile.data.value.teacher.grade }}</dd><dt>教龄 / 阶段</dt><dd>{{ profile.data.value.teacher.teaching_years }}年 / {{ profile.data.value.teacher.stage }}</dd><dt>数据聚类画像</dt><dd>{{ profile.data.value.cluster?.name || '完整样本不足或个人数据待补齐' }}</dd></dl><el-button type="primary" plain @click="router.push('/paths?teacher='+selected)">查看个性化提升路径</el-button></section>
      <ChartCard title="个人四维能力画像" :subtitle="'与同校 '+profile.data.value.benchmark_count+' 名教师匿名均值比较'" :option="chart" :height="365" :loading="profile.loading.value"><div class="chart-note">缺失维度不按零分绘制；综合评价采用当前设定权重。</div></ChartCard>
    </div>
    <div class="diagnosis-grid" v-if="profile.data.value"><article v-for="(dimension,i) in dimensions" :key="dimension" class="panel dimension-card"><span>{{ dimension }}</span><strong>{{ fmt(profile.data.value.teacher.features[i]) }}<small>/ 100</small></strong><el-progress :percentage="profile.data.value.teacher.features[i] || 0" :show-text="false" :color="['#3276ef','#13b6aa','#8b79df','#e8b253'][i]" /><p>{{ profile.data.value.teacher.features[i]==null?'数据缺失，优先补齐观测':profile.data.value.teacher.features[i]<70?'建议作为重点提升方向':'继续通过教学实践巩固发展' }}</p><small>来源：{{ profile.data.value.teacher.evidence.sources[i] }}</small></article></div>
  </template>
  <section class="panel" v-if="profile.data.value"><div class="panel-heading"><h3>指标计算依据与输入记录</h3><span class="muted">分析快照 #{{ profile.data.value.run_id }}</span></div><el-descriptions :column="3" border size="small">
    <el-descriptions-item label="观察周期">{{ profile.data.value.teacher.evidence.period.join(' 至 ') }}</el-descriptions-item>
    <el-descriptions-item label="AI有效场景">{{ profile.data.value.teacher.evidence.scene_count }} / 6</el-descriptions-item>
    <el-descriptions-item label="工具次数 / 目标">{{ profile.data.value.teacher.evidence.usage_count }} / {{ profile.data.value.teacher.evidence.usage_target }}</el-descriptions-item>
    <el-descriptions-item label="最近自评均值">{{ fmt(profile.data.value.teacher.evidence.survey_mean,3) }} / 5</el-descriptions-item>
    <el-descriptions-item label="问卷日期与记录">{{ profile.data.value.teacher.evidence.survey_date || '缺失' }} · #{{ profile.data.value.teacher.evidence.survey_id || '—' }}</el-descriptions-item>
    <el-descriptions-item label="培训学时 / 目标">{{ profile.data.value.teacher.training_hours }} / {{ profile.data.value.teacher.evidence.training_target }}</el-descriptions-item>
    </el-descriptions><p class="chart-note">A=有效场景/6；F=有效次数/目标（最高100）；Q=(问卷均值−1)/4×100；T综合学时、完成率和考核。综合评价采用当前配置权重，源数据完整性不足时保留缺失。</p></section>
  <div class="chart-grid"><ChartCard title="教师画像类别分布" subtitle="Python K-Means · 标准化特征 · 固定随机种子" :option="distribution" :height="300" :loading="clusters.loading.value" :empty="clusters.data.value?.status!=='ok'" /><ChartCard title="画像群体特征对比" :subtitle="clusters.data.value?.status==='ok'?'K='+clusters.data.value.k+' · 轮廓系数 '+fmt(clusters.data.value.silhouette,3):clusters.data.value?.reason" :option="centers" :height="300" :loading="clusters.loading.value" :empty="clusters.data.value?.status!=='ok'" /></div>
  <div v-if="clusters.data.value?.status==='ok'" class="method-note">完整样本 {{ clusters.data.value.sample_size-clusters.data.value.excluded_count }} 人，排除缺失 {{ clusters.data.value.excluded_count }} 人。聚类名称由实际中心特征生成，不预设教师类型。</div>
</template>
