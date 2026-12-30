<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import BackToTop from '@/components/BackToTop.vue'
import ThemeToggle from '@/components/ThemeToggle.vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()

const isDocPage = computed(() => route.path.startsWith('/documents/'))

const activeNav = computed(() => {
  if (route.path.startsWith('/search')) return 'search'
  if (route.path.startsWith('/qa')) return 'qa'
  if (route.path.startsWith('/highlights')) return 'highlights'
  if (route.path.startsWith('/leaderboard')) return 'leaderboard'
  return 'home'
})

function goProfile() {
  router.push('/profile')
}

function logout() {
  auth.logout()
  router.push('/login')
}

onMounted(() => {
  void auth.loadMe()
})
</script>

<template>
  <div class="app-shell">
    <header class="topbar">
      <div class="topbar-inner" :class="{ 'topbar-inner--wide': isDocPage }">
        <router-link to="/" class="brand">
          <span class="brand-mark">高项</span>
          <span class="brand-text">软考高项知识库</span>
        </router-link>
        <nav class="nav">
          <router-link to="/" class="nav-link" :class="{ active: activeNav === 'home' }">
            知识地图
          </router-link>
          <router-link to="/search" class="nav-link" :class="{ active: activeNav === 'search' }">
            搜索
          </router-link>
          <router-link to="/qa" class="nav-link" :class="{ active: activeNav === 'qa' }">
            AI 问答
          </router-link>
          <router-link
            to="/highlights"
            class="nav-link"
            :class="{ active: activeNav === 'highlights' }"
          >
            速记
          </router-link>
          <router-link
            to="/leaderboard"
            class="nav-link"
            :class="{ active: activeNav === 'leaderboard' }"
          >
            排行榜
          </router-link>
          <a
            href="https://rk.xieboke.net/#/"
            class="nav-link"
            target="_blank"
            rel="noopener noreferrer"
          >
            十五至尊图
          </a>
        </nav>
        <div class="topbar-actions">
          <ThemeToggle />
          <el-dropdown trigger="click">
            <span class="user-chip">
              <el-icon><User /></el-icon>
              <span class="user-name">{{ auth.user?.username || '用户' }}</span>
              <el-icon><ArrowDown /></el-icon>
            </span>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item disabled>已登录：{{ auth.user?.username }}</el-dropdown-item>
                <el-dropdown-item @click="goProfile">个人中心</el-dropdown-item>
                <el-dropdown-item divided @click="logout">退出登录</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </div>
    </header>
    <main class="page-main" :class="{ 'page-main--doc': isDocPage }">
      <router-view />
    </main>
    <BackToTop />
  </div>
</template>
