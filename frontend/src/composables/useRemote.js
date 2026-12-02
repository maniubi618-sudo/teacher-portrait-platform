import { ref, computed, watch, onScopeDispose, unref } from 'vue'
import { http } from '../api'
import { useFilters } from '../stores/filters'
export function useRemote(path, extra = () => ({})) {
  const filters = useFilters(), data = ref(null), loading = ref(false), error = ref('')
  let current, timer
  const signature = computed(() => JSON.stringify([unref(path), filters.query, extra(), filters.revision]))
  async function reload() {
    current?.abort()
    const controller = new AbortController(); current = controller
    const target = unref(path)
    if (!target) { data.value = null; loading.value = false; return }
    loading.value = true; error.value = ''
    try {
      const result = await http.get(target, { params: { ...filters.query, ...extra() }, signal: controller.signal })
      if (!controller.signal.aborted) data.value = result
    } catch (e) { if (!controller.signal.aborted) error.value = e.message }
    finally { if (current === controller) loading.value = false }
  }
  watch(signature, (_, previous) => {
    clearTimeout(timer); current?.abort()
    if (previous === undefined) reload()
    else timer = setTimeout(reload, 200)
  }, { immediate: true })
  onScopeDispose(() => { clearTimeout(timer); current?.abort() })
  return { data, loading, error, reload }
}
