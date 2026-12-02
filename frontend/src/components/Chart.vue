<script setup>
import { ref, onMounted, onBeforeUnmount, watch, nextTick } from 'vue'
import * as echarts from 'echarts'
import 'echarts-wordcloud'
const props = defineProps({ option: Object, height: { type: [Number,String], default: 280 }, empty: Boolean })
const emit = defineEmits(['select'])
const root = ref()
let chart, observer
function render() { if (chart && props.option) chart.setOption(props.option, { notMerge: true }) }
onMounted(async () => {
  await nextTick()
  chart = echarts.init(root.value, null, { renderer: 'canvas' })
  chart.on('click', params => emit('select', params))
  observer = new ResizeObserver(() => chart?.resize()); observer.observe(root.value); render()
})
watch(() => props.option, render, { deep: true })
onBeforeUnmount(() => { observer?.disconnect(); chart?.dispose(); chart = null })
</script>
<template><div class="chart-wrap" :style="{ height: typeof height === 'number' ? height+'px' : height }"><div ref="root" class="chart-canvas"></div><div v-if="empty" class="chart-empty">当前筛选下暂无有效数据</div></div></template>
