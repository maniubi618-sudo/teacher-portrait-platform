<script setup>
import Chart from './Chart.vue'
defineProps({ title: String, subtitle: String, option: Object, height: [Number,String], empty: Boolean, loading: Boolean })
defineEmits(['select'])
</script>
<template><section class="panel" v-loading="loading"><div class="panel-heading"><div><h3>{{ title }}</h3><p v-if="subtitle">{{ subtitle }}</p></div><slot name="action" /></div><Chart v-if="option" :option="option" :height="height || 280" :empty="empty" @select="$emit('select',$event)" /><slot /></section></template>
