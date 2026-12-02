export const colors = ['#3276ef','#13b6aa','#8b79df','#f0b552','#e68183','#79a7cf']
export const fmt = (v, digits = 1) => v == null || !Number.isFinite(Number(v)) ? '—' : (Math.abs(Number(v)) < .5 * 10 ** -digits ? 0 : Number(v)).toLocaleString('zh-CN', { maximumFractionDigits: digits })
export const base = {
  color: colors, textStyle: { fontFamily: 'Microsoft YaHei, PingFang SC, sans-serif', color: '#7e8ca1', fontSize: 11 },
  tooltip: { trigger: 'item', confine: true, backgroundColor: '#fff', borderColor: '#e6edf6', textStyle: { color: '#28415e', fontSize: 12 } }
}
export const grid = { left: 16, right: 25, top: 20, bottom: 18, containLabel: true }
export const valueAxis = { type: 'value', axisLabel: { color: '#8c9aad' }, splitLine: { lineStyle: { color: '#eef2f7', type: 'dashed' } } }
export function bars(items, key = 'score', horizontal = false) {
  const names = items.map(x=>x.name), values = items.map(x=>x[key])
  const category = { type: 'category', data: names, axisTick: { show: false }, axisLine: { show: false }, axisLabel: { color: '#77889f', width: horizontal ? 155 : 85, overflow: 'truncate', fontSize: 11 } }
  return { ...base, grid: { ...grid, left: horizontal ? 4 : 15 }, xAxis: horizontal ? valueAxis : category, yAxis: horizontal ? { ...category, inverse: true } : valueAxis,
    series: [{ type: 'bar', data: values, barMaxWidth: horizontal ? 15 : 26, itemStyle: { borderRadius: horizontal ? [0,4,4,0] : [4,4,0,0] }, label: { show: horizontal, position: 'right', color: '#6d7d92', formatter: p => fmt(p.value) } }] }
}
export function radar(series, names) {
  return { ...base, tooltip: { ...base.tooltip, trigger: 'item' }, legend: { bottom: 0, textStyle: { color: '#7b8ba1', fontSize: 11 } },
    radar: { center: ['50%','46%'], radius: '63%', splitNumber: 5, indicator: names.map(name=>({ name, max: 100 })), axisName: { color: '#62758f', fontSize: 11 }, splitLine: { lineStyle: { color: '#e5ecf6' } }, axisLine: { lineStyle: { color: '#e5ecf6' } }, splitArea: { areaStyle: { color: ['#fbfcfe','#f2f6fc'] } } },
    series: [{ type: 'radar', symbolSize: 4, data: series.filter(s=>s.value?.every(v=>v!=null)).map(s=>({ ...s, areaStyle: { opacity: .1 }, lineStyle: { width: 2 } })) }] }
}
export const dimensions = ['AI场景覆盖度','工具使用频率','教学能力自评','培训参与度']
