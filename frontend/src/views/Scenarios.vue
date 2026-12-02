<script setup>
import { computed } from 'vue'
import { useRemote } from '../composables/useRemote'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import { base, bars, dimensions, fmt } from '../utils/charts'
const scenes=useRemote('/scenarios'), regression=useRemote('/analysis/regression')
const ranking=computed(()=>bars(scenes.data.value?.items || [],'count',true))
const coverage=computed(()=>bars(scenes.data.value?.items || [],'coverage'))
const sankey=computed(()=>({...base,series:[{type:'sankey',left:90,right:100,top:15,bottom:15,nodeWidth:12,nodeGap:20,layoutIterations:30,data:scenes.data.value?.sankey.nodes || [],links:scenes.data.value?.sankey.links || [],lineStyle:{color:'gradient',opacity:.17,curveness:.5},emphasis:{focus:'adjacency'},label:{fontSize:11,color:'#526b87'}}]}))
const cloud=computed(()=>({...base,series:[{type:'wordCloud',shape:'circle',width:'95%',height:'92%',sizeRange:[14,38],rotationRange:[0,0],gridSize:12,layoutAnimation:false,drawOutOfBound:false,data:scenes.data.value?.words.map((w,i)=>({...w,textStyle:{color:base.color[i%6]}})) || []}]}))
const correlation=computed(()=>{
  const points=[]
  for(const p of scenes.data.value?.correlation.pairs || []) if(p.r!=null) { points.push([p.i,p.j,p.r,p.n,p.p]);if(p.i!==p.j)points.push([p.j,p.i,p.r,p.n,p.p]) }
  return {...base,tooltip:{...base.tooltip,formatter:p=>dimensions[p.data[0]]+' / '+dimensions[p.data[1]]+'<br>r='+fmt(p.data[2],3)+'，n='+p.data[3]+'，p='+fmt(p.data[4],5)},grid:{left:15,right:20,top:10,bottom:65,containLabel:true},xAxis:{type:'category',data:dimensions,axisLabel:{fontSize:10}},yAxis:{type:'category',data:dimensions,axisLabel:{fontSize:10}},visualMap:{min:-1,max:1,bottom:0,left:'center',orient:'horizontal',inRange:{color:['#e5a0a5','#f5f7fb','#3276ef']},textStyle:{fontSize:10}},series:[{type:'heatmap',data:points,label:{show:true,fontSize:12,formatter:p=>fmt(p.data[2],2)},itemStyle:{borderColor:'#fff',borderWidth:3}}]}
})
</script>
<template><PageState :error="scenes.error.value" @retry="scenes.reload" />
  <div class="scene-metrics"><article v-for="item in scenes.data.value?.items" :key="item.name" class="panel"><span>{{ item.name }}</span><strong>{{ fmt(item.coverage) }}<small>%</small></strong><p>{{ fmt(item.count,0) }} 次有效应用</p></article></div>
  <div class="chart-grid dashboard-top"><ChartCard title="AI教学场景应用流向" subtitle="学科 → 场景 · 连线为有效应用次数" :option="sankey" :height="350" :loading="scenes.loading.value" :empty="!scenes.data.value?.sankey.links.length" /><ChartCard title="数字化应用关键词" subtitle="由实际场景与学科应用计数生成" :option="cloud" :height="350" :loading="scenes.loading.value" :empty="!scenes.data.value?.words.length" /></div>
  <div class="chart-grid"><ChartCard title="场景应用热度排行" subtitle="使用次数；同一教师可多次贡献" :option="ranking" :loading="scenes.loading.value" /><ChartCard title="四维指标相关性" subtitle="Pearson · 成对有效样本 · 鼠标查看样本量与p值" :option="correlation" :loading="scenes.loading.value" /></div>
  <section class="panel" v-loading="regression.loading.value"><div class="panel-heading"><div><h3>多元线性回归 · 相关因素探索</h3><p>因变量：次月工具使用得分；解释变量：上月四维指标与教龄；每名教师一条相邻月记录</p></div><el-tag type="info">OLS · HC3</el-tag></div>
    <PageState :error="regression.error.value" @retry="regression.reload" />
    <template v-if="regression.data.value?.status==='ok'"><div class="model-summary"><span>有效教师 <b>{{ regression.data.value.sample_size }}</b></span><span>R² <b>{{ fmt(regression.data.value.r_squared,3) }}</b></span><span>调整 R² <b>{{ fmt(regression.data.value.adjusted_r_squared,3) }}</b></span><span>BP 检验 p <b>{{ fmt(regression.data.value.diagnostics.breusch_pagan_p,4) }}</b></span><span>残差 JB 检验 p <b>{{ fmt(regression.data.value.diagnostics.jarque_bera_p,4) }}</b></span></div>
      <el-table :data="regression.data.value.coefficients" stripe><el-table-column prop="name" label="变量" /><el-table-column label="回归系数"><template #default="{row}">{{ fmt(row.coefficient,4) }}</template></el-table-column><el-table-column label="标准误"><template #default="{row}">{{ fmt(row.se,4) }}</template></el-table-column><el-table-column label="p 值"><template #default="{row}">{{ row.p<.0001?'＜0.0001':fmt(row.p,4) }}</template></el-table-column><el-table-column label="95% 置信区间"><template #default="{row}">[{{ fmt(row.ci_low,3) }}, {{ fmt(row.ci_high,3) }}]</template></el-table-column></el-table>
      <div class="chart-note">共线性诊断 VIF：{{ regression.data.value.diagnostics.vif.map(v=>v.name+' '+fmt(v.value,2)).join('；') }}</div></template>
    <el-empty v-else-if="!regression.loading.value && !regression.error.value" :description="regression.data.value?.reason || '暂无回归结果'" :image-size="70" />
    <div class="method-note">相关与回归结果来自模拟数据，仅用于展示统计分析方法，不构成因果关系或真实教育规律。桑基图流量与回归系数分别计算。</div>
  </section>
</template>
