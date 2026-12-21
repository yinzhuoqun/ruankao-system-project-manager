<script setup lang="ts">
import { reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { apiErrorMessage } from '@/api/http'
import { useAuthStore } from '@/stores/auth'

const auth = useAuthStore()
const router = useRouter()
const route = useRoute()

const tab = ref<'login' | 'register'>('login')
const loading = ref(false)
const loginForm = reactive({ username: '', password: '' })
const registerForm = reactive({ username: '', password: '', confirm: '' })

async function submitLogin() {
  if (!loginForm.username.trim() || !loginForm.password) {
    ElMessage.warning('请输入用户名和密码')
    return
  }
  loading.value = true
  try {
    await auth.login(loginForm.username.trim(), loginForm.password)
    ElMessage.success('登录成功')
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : '/'
    router.push(redirect)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '登录失败'))
  } finally {
    loading.value = false
  }
}

async function submitRegister() {
  if (!/^[A-Za-z0-9_]{3,32}$/.test(registerForm.username)) {
    ElMessage.warning('用户名需为 3–32 位字母、数字或下划线')
    return
  }
  if (registerForm.password.length < 6) {
    ElMessage.warning('密码至少 6 位')
    return
  }
  if (registerForm.password !== registerForm.confirm) {
    ElMessage.warning('两次输入的密码不一致')
    return
  }
  loading.value = true
  try {
    await auth.register(registerForm.username, registerForm.password)
    ElMessage.success('注册成功，已自动登录')
    router.push('/')
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '注册失败'))
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <div class="login-brand">
        <span class="brand-mark">高项</span>
        <div>
          <div class="login-title">软考高项知识库</div>
          <div class="login-sub">信息系统项目管理师（第 4 版）· 24 章知识点</div>
        </div>
      </div>

      <div class="login-tabs">
        <button class="login-tab" :class="{ active: tab === 'login' }" @click="tab = 'login'">
          登录
        </button>
        <button class="login-tab" :class="{ active: tab === 'register' }" @click="tab = 'register'">
          注册
        </button>
      </div>

      <form v-if="tab === 'login'" class="login-form" @submit.prevent="submitLogin">
        <label class="field-label" for="login-username">用户名</label>
        <el-input
          id="login-username"
          v-model="loginForm.username"
          size="large"
          placeholder="请输入用户名"
          autocomplete="username"
        />
        <label class="field-label" for="login-password">密码</label>
        <el-input
          id="login-password"
          v-model="loginForm.password"
          size="large"
          type="password"
          show-password
          placeholder="请输入密码"
          autocomplete="current-password"
          @keyup.enter="submitLogin"
        />
        <el-button type="primary" size="large" class="login-submit" :loading="loading" native-type="submit">
          登录
        </el-button>
        <p class="login-tip">还没有账号？<button type="button" class="text-link" @click="tab = 'register'">立即注册</button></p>
      </form>

      <form v-else class="login-form" @submit.prevent="submitRegister">
        <label class="field-label" for="reg-username">用户名</label>
        <el-input
          id="reg-username"
          v-model="registerForm.username"
          size="large"
          placeholder="3–32 位字母、数字或下划线"
          autocomplete="username"
        />
        <label class="field-label" for="reg-password">密码</label>
        <el-input
          id="reg-password"
          v-model="registerForm.password"
          size="large"
          type="password"
          show-password
          placeholder="至少 6 位"
          autocomplete="new-password"
        />
        <label class="field-label" for="reg-confirm">确认密码</label>
        <el-input
          id="reg-confirm"
          v-model="registerForm.confirm"
          size="large"
          type="password"
          show-password
          placeholder="再次输入密码"
          autocomplete="new-password"
          @keyup.enter="submitRegister"
        />
        <el-button type="primary" size="large" class="login-submit" :loading="loading" native-type="submit">
          注册并登录
        </el-button>
        <p class="login-tip">已有账号？<button type="button" class="text-link" @click="tab = 'login'">返回登录</button></p>
      </form>
    </div>
  </div>
</template>
