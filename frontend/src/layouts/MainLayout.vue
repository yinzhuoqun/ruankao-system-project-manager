<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted } from 'vue'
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
  if (route.path.startsWith('/wrong-book')) return 'wrong-book'
  if (route.path.startsWith('/mock-exam')) return 'mock'
  if (route.path.startsWith('/cases')) return 'cases'
  if (route.path.startsWith('/notes')) return 'notes'
  if (route.path.startsWith('/leaderboard')) return 'leaderboard'
  return 'home'
})

function goProfile() {
  router.push('/profile')
}

function openExtraSite() {
  window.open('https://rk.xieboke.net/#/', '_blank', 'noopener,noreferrer')
}

function logout() {
  auth.logout()
  router.push('/login')
}

function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    if (route.path.startsWith('/search')) {
      // 已在搜索页时直接聚焦搜索框
      window.dispatchEvent(new CustomEvent('focus-search'))
    } else {
      router.push({ path: '/search', query: { focus: '1' } })
    }
  }
}

onMounted(() => {
  window.addEventListener('keydown', onGlobalKeydown)
  void auth.loadMe()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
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
            to="/wrong-book"
            class="nav-link nav-link-secondary"
            :class="{ active: activeNav === 'wrong-book' }"
          >
            错题本
          </router-link>
          <router-link
            to="/notes"
            class="nav-link nav-link-secondary"
            :class="{ active: activeNav === 'notes' }"
          >
            我的笔记
          </router-link>
          <router-link
            to="/mock-exam"
            class="nav-link nav-link-secondary"
            :class="{ active: activeNav === 'mock' }"
          >
            模考
          </router-link>
          <router-link
            to="/cases"
            class="nav-link nav-link-secondary"
            :class="{ active: activeNav === 'cases' }"
          >
            案例
          </router-link>
          <router-link
            to="/leaderboard"
            class="nav-link nav-link-secondary"
            :class="{ active: activeNav === 'leaderboard' }"
          >
            排行榜
          </router-link>
          <a
            href="https://rk.xieboke.net/#/"
            class="nav-link nav-link-secondary"
            target="_blank"
            rel="noopener noreferrer"
          >
            十五至尊图
          </a>
          <el-dropdown class="nav-more" trigger="click">
            <button type="button" class="nav-link nav-more-btn">
              更多
              <el-icon><ArrowDown /></el-icon>
            </button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="router.push('/wrong-book')">错题本</el-dropdown-item>
                <el-dropdown-item @click="router.push('/notes')">我的笔记</el-dropdown-item>
                <el-dropdown-item @click="router.push('/mock-exam')">模考</el-dropdown-item>
                <el-dropdown-item @click="router.push('/cases')">案例自评</el-dropdown-item>
                <el-dropdown-item @click="router.push('/leaderboard')">排行榜</el-dropdown-item>
                <el-dropdown-item @click="openExtraSite">十五至尊图</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </nav>
        <div class="topbar-actions">
          <ThemeToggle />
          <router-link
            v-if="!auth.isLoggedIn"
            :to="{ path: '/login', query: { redirect: route.fullPath } }"
            class="login-entry"
          >
            登录 / 注册
          </router-link>
          <el-dropdown v-else trigger="click">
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
