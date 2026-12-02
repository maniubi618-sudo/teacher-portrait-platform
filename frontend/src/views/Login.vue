<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuth } from '../stores/auth'
const router = useRouter(), auth = useAuth()
const form = ref({ username: 'admin', password: '' }), busy = ref(false), error = ref('')
async function submit() {
  busy.value = true; error.value = ''
  try { await auth.login(form.value); router.push('/') } catch(e) { error.value = e.message } finally { busy.value = false }
}
</script>
<template>
  <div class="login-page">
    <section class="login-intro"><div class="brand-mark">师数<span>TEACHER INSIGHT</span></div>
      <div class="login-orbit"><div class="orbit-inner"><b>诊断 · 反馈 · 改进</b><span>让每一次成长，都有数据可循</span></div><i></i><i></i><i></i></div>
      <p class="eyebrow">DIGITAL TEACHER DEVELOPMENT</p><h1>看见教师的能力，<br>连接发展的可能。</h1>
      <p>多源数据融合 · 四维能力画像 · 个性化提升路径</p><small>Python + ECharts 本科毕业设计演示系统</small>
    </section>
    <section class="login-panel"><div class="login-form"><span class="badge">模拟演示数据</span><h2>欢迎登录</h2><p class="muted">教师画像及提升路径可视化平台</p>
      <el-alert v-if="error" :title="error" type="error" :closable="false" />
      <el-form @submit.prevent="submit" label-position="top">
        <el-form-item label="账号"><el-input v-model="form.username" size="large" placeholder="请输入账号" autocomplete="username" /></el-form-item>
        <el-form-item label="密码"><el-input v-model="form.password" size="large" type="password" show-password placeholder="请输入密码" autocomplete="current-password" @keyup.enter="submit" /></el-form-item>
        <el-button type="primary" size="large" :loading="busy" class="full" @click="submit">登 录 平 台</el-button>
      </el-form>
      <div class="demo-hint">演示账号：admin / school_admin / researcher / teacher / authority<br>演示密码：Demo@2026<br>所有教师与学校均为虚构，仅用于功能演示。</div>
    </div><footer>能力评价与推荐规则为演示假设，不构成实证教育结论。</footer></section>
  </div>
</template>
