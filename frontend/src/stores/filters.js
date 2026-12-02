import { defineStore } from 'pinia'
export const initialFilters = () => ({
  province: '', city: '', district: '', school_id: '', subject_id: '', grade: '', stage: '',
  years_min: '', years_max: '', start_date: '2026-05-01', end_date: '2026-10-31'
})
export function cleanParams(values) {
  return Object.fromEntries(Object.entries(values).filter(([,v]) => v !== '' && v !== null && v !== undefined))
}
export const useFilters = defineStore('filters', {
  state: () => ({ values: initialFilters(), options: null, revision: 0, publicMode: false }),
  getters: { query: state => cleanParams(state.values) },
  actions: {
    patch(values) { this.values = { ...this.values, ...values } },
    reset() { this.values = initialFilters() },
    refresh() { this.revision++ }
  }
})
