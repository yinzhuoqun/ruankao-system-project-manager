<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchAdminAiUsage, fetchAdminUsers, updateAdminUser } from '@/api'
import { apiErrorMessage } from '@/api/http'
import { useAuthStore } from '@/stores/auth'
import type { AdminUserOut, AiUsageLogOut } from '@/types'

const auth = useAuthStore()

const SCENE_LABELS: Record<string, string> = {
  qa: 'AI 问答',
  qa_suggestions: 'AI 推荐问题',
  goal_suggestions: 'AI 鼓励语',
}

const users = ref<AdminUserOut[]>([])
const loading = ref(true)
const savingKey = ref('')
const drawerVisible = ref(false)
const drawerUser = ref<AdminUserOut | null>(null)
const usageLogs = ref<AiUsageLogOut[]>([])
const usageLoading = ref(false)

const stats = computed(() => {
  const list = users.value
  return {
    total: list.length,
    aiUsers: list.filter((item) => item.ai_call_count > 0).length,
    aiCalls: list.reduce((sum, item) => sum + item.ai_call_count, 0),
    loginDisabled: list.filter((item) => item.login_disabled).length,
    aiDisabled: list.filter((item) => item.ai_disabled).length,
  }
})

function formatTime(value?: string | null): string {
  if (!value) return '-'
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

function sceneLabel(scene: string): string {
  return SCENE_LABELS[scene] || scene
}

function sceneSummary(user: AdminUserOut): string {
  const entries = Object.entries(user.ai_scene_counts || {})
  if (!entries.length) return '未使用'
  return entries.map(([scene, count]) => `${sceneLabel(scene)} ${count}`).join(' · ')
}

async function loadUsers() {
  loading.value = true
  try {
    users.value = await fetchAdminUsers()
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载用户列表失败'))
  } finally {
    loading.value = false
  }
}

async function toggleUser(
  user: AdminUserOut,
  field: 'is_admin' | 'login_disabled' | 'ai_disabled',
  value: boolean,
) {
  const key = `${user.id}:${field}`
  savingKey.value = key
  try {
    const updated = await updateAdminUser(user.id, { [field]: value })
    const index = users.value.findIndex((item) => item.id === user.id)
    if (index >= 0) users.value[index] = updated
    if (field === 'is_admin') {
      ElMessage.success(value ? `已设置 ${user.username} 为管理员` : `已取消 ${user.username} 管理员权限`)
    } else if (field === 'login_disabled') {
      ElMessage.success(value ? `已禁止 ${user.username} 登录` : `已恢复 ${user.username} 登录`)
    } else {
      ElMessage.success(value ? `已禁止 ${user.username} 使用 AI` : `已恢复 ${user.username} 使用 AI`)
    }
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '操作失败'))
  } finally {
    if (savingKey.value === key) savingKey.value = ''
  }
}

function handleAdminChange(user: AdminUserOut, value: string | number | boolean) {
  void toggleUser(user, 'is_admin', Boolean(value))
}

function handleLoginChange(user: AdminUserOut, value: string | number | boolean) {
  void toggleUser(user, 'login_disabled', Boolean(value))
}

function handleAiChange(user: AdminUserOut, value: string | number | boolean) {
  void toggleUser(user, 'ai_disabled', Boolean(value))
}

async function openUsage(user: AdminUserOut) {
  drawerUser.value = user
  drawerVisible.value = true
  usageLogs.value = []
  usageLoading.value = true
  try {
    usageLogs.value = await fetchAdminAiUsage(user.id, 100)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载 AI 使用记录失败'))
  } finally {
    usageLoading.value = false
  }
}

onMounted(() => {
  void loadUsers()
})
</script>

<template>
  <div class="admin-page">
    <div class="admin-head">
      <div>
        <router-link to="/profile" class="admin-back">← 返回个人中心</router-link>
        <h1 class="admin-title">站点管理</h1>
        <p class="admin-sub">管理用户登录与 AI 使用权限，查看各用户的 AI 使用情况。</p>
      </div>
      <el-button :loading="loading" @click="loadUsers">刷新</el-button>
    </div>

    <div class="admin-stats">
      <div class="admin-stat">
        <span class="admin-stat-num">{{ stats.total }}</span>
        <span class="admin-stat-label">用户总数</span>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-num">{{ stats.aiUsers }}</span>
        <span class="admin-stat-label">使用过 AI 的用户</span>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-num">{{ stats.aiCalls }}</span>
        <span class="admin-stat-label">AI 调用总次数</span>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-num">{{ stats.loginDisabled }}</span>
        <span class="admin-stat-label">已禁止登录</span>
      </div>
      <div class="admin-stat">
        <span class="admin-stat-num">{{ stats.aiDisabled }}</span>
        <span class="admin-stat-label">已禁止 AI</span>
      </div>
    </div>

    <section class="admin-card">
      <div class="admin-table-wrap">
        <table class="admin-table">
          <thead>
            <tr>
              <th>ID</th>
              <th>用户</th>
              <th>注册时间</th>
              <th>最近来访</th>
              <th>AI 使用情况</th>
              <th>最近使用</th>
              <th>管理员</th>
              <th>禁止登录</th>
              <th>禁止 AI</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="user in users" :key="user.id">
              <td>{{ user.id }}</td>
              <td>
                <div class="admin-user-cell">
                  <span class="admin-username">
                    {{ user.username }}
                    <span v-if="user.is_admin" class="admin-badge">管理员</span>
                  </span>
                  <span class="admin-user-mail">{{ user.email || '未绑定邮箱' }}</span>
                </div>
              </td>
              <td class="admin-muted">{{ formatTime(user.created_at) }}</td>
              <td class="admin-muted">{{ formatTime(user.last_seen_at) }}</td>
              <td>
                <div class="admin-usage-cell">
                  <span class="admin-usage-count">{{ user.ai_call_count }} 次</span>
                  <span class="admin-muted admin-scene-summary">{{ sceneSummary(user) }}</span>
                </div>
              </td>
              <td class="admin-muted">{{ formatTime(user.last_ai_at) }}</td>
              <td>
                <el-switch
                  :model-value="user.is_admin"
                  :disabled="user.id === auth.user?.id"
                  :loading="savingKey === `${user.id}:is_admin`"
                  @change="handleAdminChange(user, $event)"
                />
              </td>
              <td>
                <el-switch
                  :model-value="user.login_disabled"
                  :disabled="user.is_admin"
                  :loading="savingKey === `${user.id}:login_disabled`"
                  @change="handleLoginChange(user, $event)"
                />
              </td>
              <td>
                <el-switch
                  :model-value="user.ai_disabled"
                  :disabled="user.is_admin"
                  :loading="savingKey === `${user.id}:ai_disabled`"
                  @change="handleAiChange(user, $event)"
                />
              </td>
              <td>
                <el-button size="small" @click="openUsage(user)">查看 AI 记录</el-button>
              </td>
            </tr>
            <tr v-if="!loading && !users.length">
              <td colspan="10" class="admin-empty">暂无用户</td>
            </tr>
          </tbody>
        </table>
        <div v-if="loading && !users.length" class="admin-empty">加载中...</div>
      </div>
    </section>

    <el-drawer
      v-model="drawerVisible"
      :title="drawerUser ? `${drawerUser.username} 的 AI 使用记录` : 'AI 使用记录'"
      size="min(520px, 92vw)"
    >
      <div class="admin-drawer-body">
        <div v-if="drawerUser" class="admin-drawer-summary">
          <div>
            <span class="admin-muted">AI 调用：</span>{{ drawerUser.ai_call_count }} 次
          </div>
          <div>
            <span class="admin-muted">AI 问答会话：</span>{{ drawerUser.conversation_count }} 个
          </div>
          <div>
            <span class="admin-muted">最近使用：</span>{{ formatTime(drawerUser.last_ai_at) }}
          </div>
        </div>
        <div v-if="usageLoading" class="admin-empty">加载中...</div>
        <div v-else-if="!usageLogs.length" class="admin-empty">该用户暂无 AI 使用记录</div>
        <div v-else class="admin-log-list">
          <div v-for="log in usageLogs" :key="log.id" class="admin-log-item">
            <div class="admin-log-head">
              <span class="admin-scene-tag">{{ sceneLabel(log.scene) }}</span>
              <span class="admin-log-time">{{ formatTime(log.created_at) }}</span>
            </div>
            <div v-if="log.detail" class="admin-log-detail">{{ log.detail }}</div>
            <div v-if="log.model" class="admin-log-model">模型：{{ log.model }}</div>
          </div>
        </div>
      </div>
    </el-drawer>
  </div>
</template>
