<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { bindEmail, changePassword, fetchGoalSuggestions, saveStudyGoal } from '@/api'
import { apiErrorMessage } from '@/api/http'
import { EMAIL_RE, useEmailCode } from '@/composables/useEmailCode'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()

const passwordForm = reactive({ oldPassword: '', newPassword: '', confirm: '' })
const submitting = ref(false)
const emailForm = reactive({ email: '', code: '' })
const bindingEmail = ref(false)
const goalText = ref(auth.user?.goal || '')
const savingGoal = ref(false)
const goalSuggestions = ref<string[]>([])
const suggestingGoal = ref(false)
let goalDirty = false

watch(
  () => auth.user?.goal,
  (goal) => {
    if (!goalDirty) goalText.value = goal || ''
  },
)

function markGoalDirty() {
  goalDirty = true
}

function applyGoalSuggestion(text: string) {
  goalText.value = text
  goalDirty = true
}

async function loadGoalSuggestions() {
  if (suggestingGoal.value) return
  suggestingGoal.value = true
  try {
    const res = await fetchGoalSuggestions()
    goalSuggestions.value = res.items
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '生成鼓励语失败'))
  } finally {
    suggestingGoal.value = false
  }
}

async function submitGoal() {
  const goal = goalText.value.trim()
  if (goal.length > 60) {
    ElMessage.warning('学习目标最多 60 字')
    return
  }
  savingGoal.value = true
  try {
    const user = await saveStudyGoal(goal)
    auth.setUser(user)
    goalDirty = false
    goalText.value = user.goal || ''
    ElMessage.success(goal ? '学习目标已保存' : '学习目标已清空')
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '学习目标保存失败'))
  } finally {
    savingGoal.value = false
  }
}

const {
  sending: bindSending,
  countdown: bindCountdown,
  handleSend: sendBindCode,
} = useEmailCode('bind_email')

const avatarText = computed(() => (auth.user?.username || '用').slice(0, 1).toUpperCase())
const hasEmail = computed(() => Boolean(auth.user?.email))

async function submitEmail() {
  const email = emailForm.email.trim()
  if (!EMAIL_RE.test(email)) {
    ElMessage.warning('请输入正确的邮箱地址')
    return
  }
  if (!/^\d{6}$/.test(emailForm.code.trim())) {
    ElMessage.warning('请输入 6 位邮箱验证码')
    return
  }
  bindingEmail.value = true
  try {
    const user = await bindEmail(email, emailForm.code.trim())
    auth.setUser(user)
    emailForm.email = ''
    emailForm.code = ''
    ElMessage.success('邮箱已保存')
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '邮箱保存失败'))
  } finally {
    bindingEmail.value = false
  }
}

function formatTime(value?: string | null): string {
  if (!value) return '-'
  // 后端存的是不带时区的 UTC 时间，补 Z 后按本地时间展示
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('zh-CN', { hour12: false })
}

async function submitPassword() {
  if (!passwordForm.oldPassword) {
    ElMessage.warning('请输入当前密码')
    return
  }
  if (passwordForm.newPassword.length < 6) {
    ElMessage.warning('新密码至少 6 位')
    return
  }
  if (passwordForm.newPassword !== passwordForm.confirm) {
    ElMessage.warning('两次输入的新密码不一致')
    return
  }
  submitting.value = true
  try {
    await changePassword(passwordForm.oldPassword, passwordForm.newPassword)
    ElMessage.success('密码修改成功，下次登录请使用新密码')
    passwordForm.oldPassword = ''
    passwordForm.newPassword = ''
    passwordForm.confirm = ''
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '密码修改失败'))
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="profile-page">
    <section class="profile-card">
      <div class="profile-header">
        <div class="profile-avatar">{{ avatarText }}</div>
        <div class="profile-heading">
          <div class="profile-name">{{ auth.user?.username || '用户' }}</div>
          <div class="profile-sub">{{ auth.user?.email || '未绑定邮箱' }}</div>
        </div>
      </div>
      <div class="profile-info">
        <div class="profile-info-row">
          <span class="profile-info-label">用户名</span>
          <span class="profile-info-value">{{ auth.user?.username || '-' }}</span>
        </div>
        <div class="profile-info-row">
          <span class="profile-info-label">邮箱</span>
          <span class="profile-info-value">{{ auth.user?.email || '未填写' }}</span>
        </div>
        <div class="profile-info-row">
          <span class="profile-info-label">注册时间</span>
          <span class="profile-info-value">{{ formatTime(auth.user?.created_at) }}</span>
        </div>
      </div>
      <div v-if="!hasEmail" class="profile-email-box">
        <div class="profile-email-tip">还没有填写邮箱，补填后需通过邮箱验证码验证，用于找回或重置密码。</div>
        <form class="profile-email-form" @submit.prevent="submitEmail">
          <label class="field-label" for="profile-email">补填邮箱</label>
          <div class="profile-email-row">
            <el-input
              id="profile-email"
              v-model="emailForm.email"
              size="large"
              placeholder="请输入邮箱地址"
              autocomplete="email"
            />
            <el-button
              size="large"
              :loading="bindSending"
              :disabled="bindCountdown > 0"
              @click="sendBindCode(emailForm.email)"
            >
              {{ bindCountdown > 0 ? `${bindCountdown}s 后重发` : '获取验证码' }}
            </el-button>
          </div>
          <div class="profile-email-row">
            <el-input
              id="profile-email-code"
              v-model="emailForm.code"
              size="large"
              maxlength="6"
              placeholder="6 位数字验证码"
              autocomplete="one-time-code"
            />
            <el-button type="primary" size="large" :loading="bindingEmail" native-type="submit">
              保存邮箱
            </el-button>
          </div>
        </form>
      </div>
    </section>

    <section v-if="auth.user?.is_admin" class="profile-card profile-admin-card">
      <div>
        <h2 class="profile-section-title">站点管理</h2>
        <p class="profile-section-tip">
          管理站点用户：禁止登录、禁止使用 AI，查看各用户的 AI 使用情况。
        </p>
      </div>
      <el-button type="primary" @click="router.push('/admin')">进入站点管理</el-button>
    </section>

    <section class="profile-card">
      <h2 class="profile-section-title">我的学习目标</h2>
      <p class="profile-section-tip">
        写一句给自己的鼓励或目标，会展示在学习排行榜上（最多 60 字）。
      </p>
      <form class="profile-form" @submit.prevent="submitGoal">
        <label class="field-label" for="profile-goal">目标 / 鼓励语</label>
        <textarea
          id="profile-goal"
          v-model="goalText"
          class="profile-goal-input"
          rows="2"
          maxlength="60"
          placeholder="例如：每天进步一点点，一次通过高项！"
          @input="markGoalDirty"
        ></textarea>
        <div class="profile-goal-foot">
          <span class="profile-goal-count">{{ goalText.length }} / 60</span>
          <el-button type="primary" :loading="savingGoal" native-type="submit">保存目标</el-button>
        </div>
      </form>
      <div class="goal-suggestions">
        <div class="goal-suggestions-head">
          <span>AI 推荐鼓励语（点击填入）</span>
          <el-button
            size="small"
            :loading="suggestingGoal"
            @click="loadGoalSuggestions"
          >
            {{ goalSuggestions.length ? '换一批' : '生成鼓励语' }}
          </el-button>
        </div>
        <div v-if="goalSuggestions.length" class="goal-suggestions-list">
          <button
            v-for="(item, index) in goalSuggestions"
            :key="index"
            class="goal-suggestion"
            :class="{ active: goalText === item }"
            type="button"
            @click="applyGoalSuggestion(item)"
          >
            {{ item }}
          </button>
        </div>
        <div v-else class="goal-suggestions-tip">
          {{ suggestingGoal ? 'AI 正在想几句合适的鼓励语...' : '点击「生成鼓励语」后才会调用 AI 生成，不点击不消耗 token' }}
        </div>
      </div>
    </section>

    <section class="profile-card">
      <h2 class="profile-section-title">修改密码</h2>
      <p class="profile-section-tip">修改后，下次登录请使用新密码；已登录的设备不受影响。</p>
      <form class="profile-form" @submit.prevent="submitPassword">
        <label class="field-label" for="profile-old-password">当前密码</label>
        <el-input
          id="profile-old-password"
          v-model="passwordForm.oldPassword"
          size="large"
          type="password"
          show-password
          placeholder="请输入当前密码"
          autocomplete="current-password"
        />
        <label class="field-label" for="profile-new-password">新密码</label>
        <el-input
          id="profile-new-password"
          v-model="passwordForm.newPassword"
          size="large"
          type="password"
          show-password
          placeholder="至少 6 位"
          autocomplete="new-password"
        />
        <label class="field-label" for="profile-confirm-password">确认新密码</label>
        <el-input
          id="profile-confirm-password"
          v-model="passwordForm.confirm"
          size="large"
          type="password"
          show-password
          placeholder="再次输入新密码"
          autocomplete="new-password"
          @keyup.enter="submitPassword"
        />
        <el-button
          type="primary"
          size="large"
          class="profile-submit"
          :loading="submitting"
          native-type="submit"
        >
          保存新密码
        </el-button>
      </form>
    </section>
  </div>
</template>
