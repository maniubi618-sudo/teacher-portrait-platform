<script setup>
import { ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useRemote } from '../composables/useRemote'
import { useFilters } from '../stores/filters'
import { useAuth } from '../stores/auth'
import { http, download } from '../api'
import PageState from '../components/PageState.vue'
import { fmt } from '../utils/charts'
const router=useRouter(), filters=useFilters(), auth=useAuth()
const page=ref(1), search=ref(''), dialog=ref(false), saving=ref(false), editedId=ref(null), form=ref({})
watch(() => JSON.stringify(filters.query), () => { page.value=1 })
const { data, loading, error, reload } = useRemote('/teachers',()=>({ page:page.value, page_size:15, search:search.value }))
function edit(row) {
  editedId.value=row?.id
  form.value=row ? { ...row } : { code:'',name:'',school_id:auth.user.school_id||filters.options?.schools[0]?.id,subject_id:filters.options?.subjects[0]?.id,grade:'7年级',teaching_years:0 }
  dialog.value=true
}
async function save() {
  saving.value=true
  try { editedId.value ? await http.put('/teachers/'+editedId.value,form.value) : await http.post('/teachers',form.value); dialog.value=false; filters.refresh(); filters.options=await http.get('/filters'); ElMessage.success('教师资料已保存') }
  catch(e) { ElMessage.error(e.message) } finally { saving.value=false }
}
async function remove(row) {
  try { await ElMessageBox.confirm('停用 '+row.name+'？历史观测数据将保留。','停用教师',{type:'warning'}); await http.delete('/teachers/'+row.id); filters.refresh(); ElMessage.success('教师已停用') } catch(e) { if(e instanceof Error) ElMessage.error(e.message) }
}
async function exportData() { try { await download('/exports/teachers',filters.query,'教师统计_模拟演示.xlsx') } catch(e) { ElMessage.error(e.message) } }
</script>
<template><PageState :error="error" @retry="reload" /><section class="panel">
  <div class="table-toolbar"><div><h3>教师档案库 <span class="count-chip">{{ data?.total || 0 }}</span></h3><p>资料、评价与个人画像关联查看</p></div><div class="toolbar-actions"><el-input v-model="search" clearable placeholder="按教师编号或名称查询" @input="page=1" style="width:220px" /><el-button @click="exportData">导出统计</el-button><el-button v-if="auth.user.role==='admin'" type="primary" @click="edit()">＋ 新增教师</el-button></div></div>
  <el-table :data="data?.items || []" v-loading="loading" stripe style="width:100%">
    <el-table-column prop="code" label="教师编号" width="118" /><el-table-column prop="name" label="教师名称" width="142"><template #default="{row}"><div class="teacher-cell"><span class="mini-avatar">{{ row.name.slice(-2) }}</span><b>{{ row.name }}</b></div></template></el-table-column>
    <el-table-column prop="school" label="所属学校" min-width="210" show-overflow-tooltip />
    <el-table-column label="地区" min-width="120"><template #default="{row}">{{ row.province }}<div class="cell-muted">{{ row.city }} · {{ row.district }}</div></template></el-table-column>
    <el-table-column prop="subject" label="学科" width="88" /><el-table-column prop="grade" label="年级" width="83" />
    <el-table-column prop="teaching_years" label="教龄" width="70"><template #default="{row}">{{ row.teaching_years }}年</template></el-table-column>
    <el-table-column prop="stage" label="发展阶段" width="100" />
    <el-table-column label="综合得分" width="100"><template #default="{row}"><b class="score-text">{{ fmt(row.score) }}</b></template></el-table-column>
    <el-table-column label="能力等级" width="115"><template #default="{row}"><el-tag :type="row.score==null?'info':row.score>=70?'success':row.score>=60?'warning':'danger'" effect="light" size="small">{{ row.level }}</el-tag></template></el-table-column>
    <el-table-column label="操作" fixed="right" :width="auth.user.role==='admin'?180:80"><template #default="{row}"><el-button link type="primary" @click="router.push('/portraits?teacher='+row.id)">画像</el-button><template v-if="auth.user.role==='admin'"><el-button link type="primary" @click="edit(row)">编辑</el-button><el-button link type="danger" @click="remove(row)">停用</el-button></template></template></el-table-column>
  </el-table>
  <div class="pagination"><span class="muted">新增教师暂无观测数据时，评价显示待补齐</span><el-pagination v-model:current-page="page" :page-size="15" :total="data?.total || 0" layout="prev,pager,next,total" /></div>
</section>
<el-dialog v-model="dialog" :title="editedId?'编辑教师资料':'新增教师'" width="540px"><el-form label-width="90px">
  <el-form-item label="教师编号"><el-input v-model="form.code" maxlength="40" /></el-form-item><el-form-item label="教师名称"><el-input v-model="form.name" maxlength="80" /></el-form-item>
  <el-form-item label="所属学校"><el-select v-model="form.school_id" filterable><el-option v-for="o in filters.options?.schools" :key="o.id" :label="o.name" :value="o.id" /></el-select></el-form-item>
  <el-form-item label="任教学科"><el-select v-model="form.subject_id"><el-option v-for="o in filters.options?.subjects" :key="o.id" :label="o.name" :value="o.id" /></el-select></el-form-item>
  <el-form-item label="任教年级"><el-select v-model="form.grade"><el-option v-for="o in ['7年级','8年级','9年级']" :key="o" :value="o" :label="o" /></el-select></el-form-item>
  <el-form-item label="教龄"><el-input-number v-model="form.teaching_years" :min="0" :max="50" /></el-form-item></el-form><template #footer><el-button @click="dialog=false">取消</el-button><el-button type="primary" :loading="saving" @click="save">保存</el-button></template></el-dialog>
</template>
