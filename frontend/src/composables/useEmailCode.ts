import { onUnmounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { sendEmailCode } from '@/api'
import { apiErrorMessage } from '@/api/http'

export const EMAIL_RE = /^[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+$/

export function useEmailCode(purpose: 'register' | 'bind_email' | 'reset_password') {
  const sending = ref(false)
  const countdown = ref(0)
  let timer: number | undefined

  function startCountdown(seconds: number) {
    countdown.value = seconds
    window.clearInterval(timer)
    timer = window.setInterval(() => {
      countdown.value -= 1
      if (countdown.value <= 0) window.clearInterval(timer)
    }, 1000)
  }

  async function handleSend(email: string) {
    const value = email.trim()
    if (!EMAIL_RE.test(value)) {
      ElMessage.warning('请输入正确的邮箱地址')
      return
    }
    sending.value = true
    try {
      const res = await sendEmailCode(value, purpose)
      ElMessage.success('验证码已发送，请查收邮箱')
      startCountdown(res.cooldown_seconds || 60)
    } catch (error) {
      ElMessage.error(apiErrorMessage(error, '验证码发送失败'))
    } finally {
      sending.value = false
    }
  }

  onUnmounted(() => window.clearInterval(timer))

  return { sending, countdown, handleSend }
}
