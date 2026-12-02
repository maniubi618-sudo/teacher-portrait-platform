<script setup>
defineProps({ error: String, empty: Boolean })
defineEmits(['retry'])
</script>
<template><el-alert v-if="error" type="error" :closable="false" class="page-alert"><template #title>{{ error }} <el-button link type="primary" @click="$emit('retry')">重新加载</el-button></template></el-alert><el-empty v-else-if="empty" description="当前筛选范围暂无数据，请调整条件" :image-size="70" /></template>
