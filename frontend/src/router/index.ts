import { createRouter, createWebHistory } from 'vue-router'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    {
      path: '/login',
      name: 'login',
      component: () => import('@/views/LoginView.vue'),
      meta: { public: true },
    },
    {
      path: '/',
      component: () => import('@/layouts/MainLayout.vue'),
      children: [
        { path: '', name: 'home', component: () => import('@/views/HomeView.vue') },
        {
          path: 'chapters/:code',
          name: 'chapter',
          component: () => import('@/views/ChapterView.vue'),
        },
        {
          path: 'documents/:id',
          name: 'document',
          component: () => import('@/views/DocumentView.vue'),
        },
        { path: 'search', name: 'search', component: () => import('@/views/SearchView.vue') },
        { path: 'qa', name: 'qa', component: () => import('@/views/QaView.vue') },
        {
          path: 'highlights',
          name: 'highlights',
          component: () => import('@/views/HighlightsView.vue'),
        },
        {
          path: 'leaderboard',
          name: 'leaderboard',
          component: () => import('@/views/LeaderboardView.vue'),
        },
        {
          path: 'profile',
          name: 'profile',
          component: () => import('@/views/ProfileView.vue'),
        },
        {
          path: 'admin',
          name: 'admin',
          component: () => import('@/views/AdminView.vue'),
        },
      ],
    },
    { path: '/:pathMatch(.*)*', redirect: '/' },
  ],
  scrollBehavior(to, _from, savedPosition) {
    if (savedPosition) return savedPosition
    if (to.hash) return false
    return { top: 0 }
  },
})

router.beforeEach((to) => {
  const token = localStorage.getItem('rk_token')
  if (!to.meta.public && !token) {
    return { name: 'login', query: { redirect: to.fullPath } }
  }
  if (to.name === 'login' && token) {
    return { name: 'home' }
  }
  if (to.name === 'admin') {
    let isAdmin = false
    try {
      isAdmin = Boolean(JSON.parse(localStorage.getItem('rk_user') || '{}').is_admin)
    } catch {
      isAdmin = false
    }
    if (!isAdmin) return { name: 'profile' }
  }
  return true
})

export default router
