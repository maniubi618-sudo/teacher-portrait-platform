import { createRouter, createWebHistory } from 'vue-router'
const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', component: () => import('../views/Login.vue') },
    { path: '/:pathMatch(.*)*', component: () => import('../views/Workspace.vue') }
  ]
})
router.beforeEach(to => {
  if (!sessionStorage.getItem('token') && to.path !== '/login') return '/login'
  if (sessionStorage.getItem('token') && to.path === '/login') return '/'
})
export default router
