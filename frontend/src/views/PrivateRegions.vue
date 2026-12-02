<script setup>
import { ref, computed, watch } from 'vue'
import * as echarts from 'echarts'
import { useRemote } from '../composables/useRemote'
import { useFilters } from '../stores/filters'
import ChartCard from '../components/ChartCard.vue'
import PageState from '../components/PageState.vue'
import { base, bars, dimensions, fmt } from '../utils/charts'
const filters=useFilters(), level=ref('province')
const { data, loading, error, reload }=useRemote('/regions',()=>({level:level.value}))
watch(data, value=>{if(value?.map.available)echarts.registerMap('authorized-regions',value.map.geojson)},{flush:'sync'})
const mapped=computed(()=>({...base,visualMap:{min:0,max:100,calculable:true,inRange:{color:['#edf4ff','#9cbef6','#3276ef']},bottom:0},series:[{type:'map',map:'authorized-regions',roam:true,label:{show:true,fontSize:10},itemStyle:{borderColor:'#fff'},data:data.value?.items.map(r=>({id:r.id,name:data.value.map.geojson?.features.find(f=>String(f.properties.adcode)===String(r.id))?.properties.name || r.name,value:r.score})) || []}]}))
const ranking=computed(()=>bars(data.value?.items || [],'score',true))
const heatmap=computed(()=>({
  ...base, tooltip:{...base.tooltip,formatter:p=>(data.value?.items[p.data[1]]?.name || '')+' · '+dimensions[p.data[0]]+'：'+fmt(p.data[2])},
  grid:{left:12,right:35,top:20,bottom:65,containLabel:true},
  xAxis:{type:'category',data:dimensions,splitArea:{show:true},axisLabel:{fontSize:10}},
  yAxis:{type:'category',data:data.value?.items.map(r=>r.name),axisLabel:{width:125,overflow:'truncate',fontSize:10},splitArea:{show:true}},
  visualMap:{min:0,max:100,calculable:true,orient:'horizontal',bottom:0,left:'center',itemWidth:10,itemHeight:140,inRange:{color:['#edf4ff','#99bafa','#286be1']},textStyle:{color:'#8c99ab',fontSize:10}},
  series:[{type:'heatmap',data:data.value?.items.flatMap((r,y)=>r.features.map((v,x)=>v==null?null:[x,y,v]).filter(Boolean)) || [],label:{show:true,color:'#345074',fontSize:10,formatter:p=>fmt(p.data[2],0)},itemStyle:{borderColor:'#fff',borderWidth:3}}]
}))
function drill(e) {
  const item=data.value?.items.find(r=>r.name===e.name || r.id===e.data?.id)
  if(!item) return
  if(level.value==='province') { filters.patch({province:item.id,city:'',district:'',school_id:''});level.value='city' }
  else if(level.value==='city') { filters.patch({city:item.id,district:'',school_id:''});level.value='district' }
  else if(level.value==='district') { filters.patch({district:item.id,school_id:''});level.value='school' }
  else filters.patch({school_id:item.id})
}
</script>
<template><PageState :error="error" @retry="reload" /><div class="section-toolbar"><div class="selection-row"><span>比较层级</span><el-radio-group v-model="level"><el-radio-button value="province">省份</el-radio-button><el-radio-button value="city">城市</el-radio-button><el-radio-button value="district">区县</el-radio-button><el-radio-button value="school">学校</el-radio-button></el-radio-group></div><span class="muted">点击排名柱形下钻到下一层级</span></div>
  <div class="insight-banner"><div><span>区域间差异 · 加权基尼系数</span><strong>{{ fmt(data?.gini,4) }}</strong></div><p>{{ data?.gini_definition }}<br><small>数值范围0—1；仅反映当前模拟样本及筛选口径。</small></p><span class="badge">可解释统计</span></div>
  <div class="chart-grid"><ChartCard :title="data?.map.available?'区域能力地理分布':'区域四维能力热力矩阵'" :subtitle="data?.map.available?data.map.source:'地图边界未配置时的自动替代视图'" :option="data?.map.available?mapped:heatmap" @select="drill" :height="Math.max(320,(data?.items.length || 0)*27+90)" :loading="loading" :empty="!data?.items.length" /><ChartCard title="区域平均能力排名" subtitle="按四维完整教师的能力评价得分排序" :option="ranking" :height="Math.max(320,(data?.items.length || 0)*27+90)" :loading="loading" :empty="!data?.items.length" @select="drill" /></div>
  <section class="panel"><div class="panel-heading"><h3>区域比较明细</h3><span class="muted">评价均分 ≠ 熵权发展指数</span></div><el-table :data="data?.items || []" stripe><el-table-column prop="name" label="区域 / 学校" min-width="210" /><el-table-column prop="count" label="教师总人数" /><el-table-column prop="valid_count" label="有效评价人数" /><el-table-column label="综合均分"><template #default="{row}">{{ fmt(row.score) }}</template></el-table-column><el-table-column v-for="(dimension,i) in dimensions" :key="dimension" :label="dimension"><template #default="{row}">{{ fmt(row.features[i]) }}</template></el-table-column></el-table></section>
  <div class="method-note"><b>地图：</b>{{ data?.map.reason }}<br><b>Moran’s I：</b>{{ data?.moran.status==='ok'?'I='+fmt(data.moran.I,4)+'，置换p='+fmt(data.moran.p_sim,4)+'；'+data.moran.note:data?.moran.reason }}</div>
</template>
