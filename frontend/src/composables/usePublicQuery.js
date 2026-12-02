import { ref, watch, onScopeDispose, toValue } from 'vue'
import { http } from '../api'

// 公开年度资料有独立口径，绝不混入教师教龄、学科或演示月份筛选。
export function usePublicQuery(path, params = () => ({})) {
  const data = ref(null), loading = ref(false), error = ref('')
  let controller, generation = 0, disposed = false
  async function reload() {
    const current = ++generation
    controller?.abort(); controller = new AbortController()
    loading.value = true; error.value = ''
    try {
      const result = await http.get(toValue(path), { params: toValue(params), signal: controller.signal })
      if (!disposed && current === generation) data.value = result
    } catch (e) {
      if (!disposed && current === generation && !controller.signal.aborted) error.value = e.message
    } finally {
      if (!disposed && current === generation) loading.value = false
    }
  }
  watch(() => JSON.stringify([toValue(path), toValue(params)]), reload, { immediate: true })
  onScopeDispose(() => { disposed = true; generation++; controller?.abort() })
  return { data, loading, error, reload }
}
