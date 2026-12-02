<script setup>
import { ref, computed, onMounted, markRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { DataAnalysis, User, Aim, Location, Connection, Guide, Histogram, FolderOpened, Setting, SwitchButton, Fold } from '@element-plus/icons-vue'
import { useAuth } from '../stores/auth'
import { useFilters } from '../stores/filters'
import { http } from '../api'
import FilterBar from '../components/FilterBar.vue'
import Dashboard from './Dashboard.vue'
import Teachers from './Teachers.vue'
import Portraits from './Portraits.vue'
import Regions from './Regions.vue'
import Scenarios from './Scenarios.vue'
import Paths from './Paths.vue'
import Development from './Development.vue'
import Settings from './Settings.vue'
import DataManagement from './DataManagement.vue'
const auth = useAuth(), filters = useFilters(), route = useRoute(), router = useRouter(), collapsed = ref(false), loadError = ref('')
const items = [
  { path: '/', name: '数据驾驶舱', en: 'OVERVIEW', icon: markRaw(DataAnalysis), view: markRaw(Dashboard) },
  { path: '/teachers', name: '教师信息管理', en: 'TEACHERS', icon: markRaw(User), view: markRaw(Teachers), roles: ['admin','researcher','teacher'] },
  { path: '/portraits', name: '教师数字画像', en: 'PORTRAITS', icon: markRaw(Aim), view: markRaw(Portraits) },
  { path: '/regions', name: '区域差异分析', en: 'REGIONAL INSIGHTS', icon: markRaw(Location), view: markRaw(Regions) },
  { path: '/scenarios', name: 'AI赋能场景分析', en: 'AI APPLICATIONS', icon: markRaw(Connection), view: markRaw(Scenarios) },
  { path: '/paths', name: '能力提升路径', en: 'GROWTH PATHWAYS', icon: markRaw(Guide), view: markRaw(Paths), roles: ['admin','researcher','teacher'] },
  { path: '/development', name: '综合发展指数', en: 'DEVELOPMENT INDEX', icon: markRaw(Histogram), view: markRaw(Development) },
  { path: '/data', name: '数据管理', en: 'DATA GOVERNANCE', icon: markRaw(FolderOpened), view: markRaw(DataManagement), roles: ['admin'] },
  { path: '/settings', name: '系统设置与指标', en: 'METHODOLOGY', icon: markRaw(Setting), view: markRaw(Settings) }
]
const visibleItems = computed(() => items.filter(x=>!x.roles || x.roles.includes(auth.user?.role)))
const active = computed(() => visibleItems.value.find(x=>x.path === route.path) || visibleItems.value[0])
const roleName = computed(() => ({admin:'管理员',researcher:'区域教研员',teacher:'一线教师',authority:'教育主管部门'}[auth.user?.role]))
async function initialize() {
  loadError.value = ''
  try { await auth.load(); filters.options = await http.get('/filters') } catch(e) { loadError.value = e.message }
}
onMounted(initialize)
async function logout() { await auth.logout(); router.push('/login') }
</script>
<template><div class="app-layout" :class="{ collapsed }">
  <aside class="sidebar"><router-link to="/" class="side-brand"><div class="logo-symbol"><span></span><span></span><span></span></div><div><strong>师数</strong><small>TEACHER INSIGHT</small></div></router-link>
    <div class="nav-section">教育数字化 · 分析工作台</div>
    <nav><router-link v-for="item in visibleItems" :key="item.path" :to="item.path" :aria-label="item.name" :title="item.name" :class="{ selected: active.path===item.path }"><el-icon><component :is="item.icon" /></el-icon><span>{{ item.name }}</span></router-link></nav>
    <div class="sidebar-foot"><span class="status-dot"></span>Python + ECharts<br><small>教师发展数据研究平台</small><div class="side-demo">模拟演示数据 · 非真实调研</div></div>
  </aside>
  <div class="main-shell"><header class="topbar"><div class="topbar-left"><el-button text :icon="Fold" @click="collapsed=!collapsed" aria-label="收起导航" /><span>教师画像及提升路径可视化平台</span></div><div class="user-info"><span class="demo-top">含模拟教师数据</span><span class="user-avatar">{{ auth.user?.display_name?.slice(0,1) }}</span><div><b>{{ auth.user?.display_name }}</b><small>{{ roleName }}</small></div><el-button text :icon="SwitchButton" @click="logout" aria-label="退出登录" /></div></header>
    <main class="workspace"><el-alert v-if="loadError" type="error" :closable="false" :title="loadError"><el-button @click="initialize">重试</el-button></el-alert>
      <template v-if="auth.user && active"><div class="page-title"><div><p>{{ active.en }}</p><h1>{{ active.name }}</h1><span>以数据理解现状，让发展路径清晰可见</span></div><div class="period-label" v-if="!filters.publicMode"><span class="status-dot"></span>演示观察期 <b>2026.05 — 2026.10</b></div><div class="period-label" v-else>公开参考资料 · 独立资料口径</div></div>
      <FilterBar v-if="!filters.publicMode" /><component :is="active.view" :key="active.path" />
      <footer class="page-footer"><span>师数 · 教师数字化发展分析平台</span><span>教师画像：模拟数据 / 公开资料：保留来源与许可</span></footer></template>
    </main>
  </div></div></template>
