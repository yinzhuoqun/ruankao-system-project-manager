<script setup lang="ts">
import { computed, nextTick, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  deleteConversation,
  fetchChapters,
  fetchConversation,
  fetchConversations,
  fetchMeta,
  fetchQaSuggestions,
} from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import type { Citation, ConversationOut, MetaResponse } from '@/types'
import { stripMarkdown } from '@/utils/markdown'

interface ChatMessage {
  id: number
  role: string
  content: string
  citations: Citation[] | null
  created_at?: string
  streaming?: boolean
}

const route = useRoute()
const router = useRouter()

const conversations = ref<ConversationOut[]>([])
const activeId = ref<number | null>(null)
const messages = ref<ChatMessage[]>([])
const chapters = ref<{ code: string; title: string }[]>([])
const chapterCode = ref('')
const question = ref('')
const sending = ref(false)
const errorMessage = ref('')
const meta = ref<MetaResponse | null>(null)
const messageListRef = ref<HTMLElement | null>(null)
const inputRef = ref<HTMLTextAreaElement | null>(null)
// 正文引用编号点击后，短暂高亮对应的引用卡片
const flashCitation = ref('')
let flashTimer: number | undefined
let abortController: AbortController | null = null

const DEFAULT_QA_SUGGESTIONS = [
  '项目章程包含哪些主要内容？',
  '挣值分析中 CV、SV、CPI、SPI 怎么计算？',
  '配置库分为哪三个层次？',
  '风险应对策略有哪些？',
]
const suggestions = ref<string[]>([])
const suggestionsLoading = ref(true)

async function loadSuggestions() {
  suggestionsLoading.value = true
  try {
    const res = await fetchQaSuggestions()
    suggestions.value = res.items.length ? res.items : DEFAULT_QA_SUGGESTIONS
  } catch {
    suggestions.value = DEFAULT_QA_SUGGESTIONS
  } finally {
    suggestionsLoading.value = false
  }
}

const chapterOptions = computed(() => [
  { label: '全库范围', value: '' },
  ...chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
])

function scrollToBottom(force = false) {
  const el = messageListRef.value
  if (!el) return
  const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 200
  if (force || nearBottom) {
    el.scrollTop = el.scrollHeight
  }
}

async function refreshConversations() {
  try {
    conversations.value = await fetchConversations()
  } catch {
    // 忽略列表刷新失败
  }
}

function startNewChat() {
  if (sending.value) return
  activeId.value = null
  messages.value = []
  errorMessage.value = ''
  question.value = ''
  router.replace({ path: '/qa' })
  nextTick(() => inputRef.value?.focus())
}

async function openConversation(id: number) {
  if (sending.value) return
  try {
    const detail = await fetchConversation(id)
    activeId.value = id
    messages.value = detail.messages.map((item) => ({
      id: item.id,
      role: item.role,
      content: item.content,
      citations: item.citations,
      created_at: item.created_at,
    }))
    errorMessage.value = ''
    router.replace({ path: '/qa', query: { c: String(id) } })
    await nextTick()
    scrollToBottom(true)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载会话失败'))
  }
}

async function removeConversation(id: number) {
  try {
    await ElMessageBox.confirm('确定删除这个会话吗？', '删除会话', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  try {
    await deleteConversation(id)
    await refreshConversations()
    if (activeId.value === id) startNewChat()
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '删除失败'))
  }
}

function pickSuggestion(text: string) {
  question.value = text
  void send()
}

function openCitation(citation: Citation) {
  router.push(`/documents/${citation.document_id}#sec-${citation.section_id}`)
}

function onAnswerClick(event: MouseEvent, msg: ChatMessage) {
  const target = event.target as HTMLElement | null
  const ref = target?.closest<HTMLElement>('.citation-ref')
  if (!ref) return
  const index = Number(ref.dataset.citation || 0)
  if (!index) return
  const body = ref.closest('.msg-body')
  const card = body?.querySelector<HTMLElement>(`.citation-card[data-citation-index="${index}"]`)
  if (!card) return
  card.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
  flashCitation.value = `${msg.id}-${index}`
  window.clearTimeout(flashTimer)
  flashTimer = window.setTimeout(() => {
    flashCitation.value = ''
  }, 1600)
}

async function copyAnswer(msg: ChatMessage) {
  const text = msg.content.trim()
  if (!text) return
  try {
    if (navigator.clipboard?.writeText) {
      await navigator.clipboard.writeText(text)
    } else {
      const textarea = document.createElement('textarea')
      textarea.value = text
      textarea.style.position = 'fixed'
      textarea.style.opacity = '0'
      document.body.appendChild(textarea)
      textarea.select()
      document.execCommand('copy')
      textarea.remove()
    }
    ElMessage.success('已复制回答')
  } catch {
    ElMessage.error('复制失败，请手动选择文本复制')
  }
}

function stopGenerating() {
  abortController?.abort()
}

function handleSseBlock(block: string, assistant: ChatMessage) {
  let event = 'message'
  let dataText = ''
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataText += line.slice(5).trim()
  }
  if (!dataText) return
  let data: Record<string, unknown>
  try {
    data = JSON.parse(dataText)
  } catch {
    return
  }
  if (event === 'citations') {
    assistant.citations = (data.citations as Citation[]) || []
    if (typeof data.conversation_id === 'number' && !activeId.value) {
      activeId.value = data.conversation_id
    }
  } else if (event === 'token') {
    assistant.content += String(data.t || '')
    void nextTick(() => scrollToBottom())
  } else if (event === 'error') {
    errorMessage.value = String(data.message || '问答出错')
    if (typeof data.conversation_id === 'number') activeId.value = data.conversation_id
  } else if (event === 'done') {
    if (typeof data.conversation_id === 'number') activeId.value = data.conversation_id
  }
}

async function send() {
  const text = question.value.trim()
  if (!text || sending.value) return
  errorMessage.value = ''
  question.value = ''
  sending.value = true

  const now = new Date().toISOString()
  messages.value.push(
    { id: -Date.now(), role: 'user', content: text, citations: null, created_at: now },
    { id: -1, role: 'assistant', content: '', citations: null, created_at: now, streaming: true },
  )
  const assistant = messages.value[messages.value.length - 1]
  await nextTick()
  scrollToBottom(true)

  const token = localStorage.getItem('rk_token') || ''
  abortController = new AbortController()
  try {
    const res = await fetch('/api/qa/stream', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        question: text,
        conversation_id: activeId.value,
        chapter_code: chapterCode.value || null,
      }),
      signal: abortController.signal,
    })
    if (res.status === 401) {
      localStorage.removeItem('rk_token')
      localStorage.removeItem('rk_user')
      window.location.href = '/login'
      return
    }
    if (!res.ok) {
      let detail = `请求失败（${res.status}）`
      try {
        const data = await res.json()
        if (typeof data?.detail === 'string') detail = data.detail
      } catch {
        // ignore
      }
      throw new Error(detail)
    }
    if (!res.body) throw new Error('浏览器不支持流式响应')
    const reader = res.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''
    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      let sep = buffer.indexOf('\n\n')
      while (sep >= 0) {
        const block = buffer.slice(0, sep)
        buffer = buffer.slice(sep + 2)
        handleSseBlock(block, assistant)
        sep = buffer.indexOf('\n\n')
      }
    }
    if (buffer.trim()) handleSseBlock(buffer, assistant)
  } catch (error) {
    const aborted = error instanceof Error && error.name === 'AbortError'
    if (!aborted) {
      errorMessage.value = error instanceof Error ? error.message : '发送失败'
    }
  } finally {
    abortController = null
    assistant.streaming = false
    const index = messages.value.findIndex((item) => item.id === -1)
    if (index >= 0 && !messages.value[index].content) {
      messages.value.splice(index, 1)
    }
    sending.value = false
    await refreshConversations()
    nextTick(() => inputRef.value?.focus())
  }
}

onMounted(async () => {
  // 从搜索页「直接问 AI」跳转过来时预填问题
  const preset = typeof route.query.q === 'string' ? route.query.q.trim() : ''
  if (preset) question.value = preset
  void loadSuggestions()
  try {
    const [chapterRes, metaRes] = await Promise.all([fetchChapters(), fetchMeta()])
    chapters.value = chapterRes.parts.flatMap((part) =>
      part.chapters.map((item) => ({ code: item.code, title: item.title })),
    )
    meta.value = metaRes
  } catch {
    // 忽略初始化失败
  }
  await refreshConversations()
  const convId = Number(route.query.c)
  if (convId && !Number.isNaN(convId)) {
    await openConversation(convId)
  }
  nextTick(() => inputRef.value?.focus())
})
</script>

<template>
  <div class="qa-page">
    <aside class="qa-sidebar">
      <el-button type="primary" class="new-chat-btn" @click="startNewChat">
        <el-icon><Plus /></el-icon>
        <span>新建对话</span>
      </el-button>
      <div class="conv-list">
        <div
          v-for="conv in conversations"
          :key="conv.id"
          class="conv-item"
          :class="{ active: conv.id === activeId }"
          @click="openConversation(conv.id)"
        >
          <span class="conv-title">{{ conv.title }}</span>
          <button class="conv-delete" title="删除会话" @click.stop="removeConversation(conv.id)">
            <el-icon><Delete /></el-icon>
          </button>
        </div>
        <el-empty v-if="!conversations.length" description="暂无历史会话" :image-size="56" />
      </div>
    </aside>

    <section class="qa-main">
      <header class="qa-header">
        <div class="qa-header-text">
          <h2>AI 知识库问答</h2>
          <p>基于 24 章学习内容与参考资料检索作答，回答仅供参考，请以教材原文为准</p>
        </div>
        <el-select v-model="chapterCode" class="scope-select" placeholder="检索范围">
          <el-option
            v-for="opt in chapterOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </header>

      <el-alert
        v-if="meta && !meta.llm_ready"
        type="warning"
        :closable="false"
        show-icon
        class="qa-alert"
        title="尚未配置大模型 API Key"
        description="请在 backend/.env 中填写 LLM_BASE_URL、LLM_API_KEY、LLM_MODEL 后重启后端服务，AI 问答即可使用。"
      />

      <div ref="messageListRef" class="chat-scroll">
        <div v-if="!messages.length" class="chat-empty">
          <div class="empty-mark">AI</div>
          <h3>向知识库提问</h3>
          <p>回答只依据知识库资料，点击回答中的 [编号] 可定位来源，点击来源卡片可跳回原文</p>
          <div v-if="suggestions.length" class="suggestion-list">
            <button
              v-for="item in suggestions"
              :key="item"
              class="suggestion"
              @click="pickSuggestion(item)"
            >
              {{ item }}
            </button>
          </div>
          <p v-else-if="suggestionsLoading" class="qa-suggestions-loading">
            正在准备推荐问题...
          </p>
        </div>

        <div v-for="msg in messages" :key="msg.id" class="msg-row" :class="msg.role">
          <div class="msg-avatar">{{ msg.role === 'user' ? '我' : 'AI' }}</div>
          <div class="msg-body">
            <div v-if="msg.role === 'user'" class="msg-bubble user-bubble">{{ msg.content }}</div>
            <template v-else>
              <div class="msg-bubble assistant-bubble" @click="onAnswerClick($event, msg)">
                <div v-if="!msg.content && msg.streaming" class="thinking">正在检索知识库…</div>
                <MarkdownView
                  v-else
                  :source="msg.content"
                  :citation-count="msg.citations?.length || 0"
                />
                <span v-if="msg.streaming && msg.content" class="cursor"></span>
              </div>
              <div v-if="msg.citations && msg.citations.length" class="citation-list">
                <button
                  v-for="citation in msg.citations"
                  :key="citation.index"
                  class="citation-card"
                  :class="{ 'citation-flash': flashCitation === `${msg.id}-${citation.index}` }"
                  :data-citation-index="citation.index"
                  @click="openCitation(citation)"
                >
                  <span class="citation-index">[{{ citation.index }}]</span>
                  <span class="citation-main">
                    <span class="citation-title">{{ citation.breadcrumb }}</span>
                    <span class="citation-snippet">{{ stripMarkdown(citation.snippet) }}</span>
                  </span>
                </button>
              </div>
              <div v-if="!msg.streaming && msg.content" class="msg-actions">
                <button type="button" class="msg-action" @click="copyAnswer(msg)">
                  <el-icon><CopyDocument /></el-icon>
                  复制
                </button>
              </div>
            </template>
          </div>
        </div>
      </div>

      <el-alert
        v-if="errorMessage"
        type="error"
        show-icon
        class="qa-error"
        :title="errorMessage"
        @close="errorMessage = ''"
      />

      <div class="composer">
        <textarea
          ref="inputRef"
          v-model="question"
          class="composer-input"
          rows="2"
          placeholder="输入你的问题，Enter 发送，Shift+Enter 换行"
          @keydown.enter.exact.prevent="send"
        ></textarea>
        <el-button
          v-if="sending"
          type="danger"
          plain
          class="composer-send"
          @click="stopGenerating"
        >
          停止生成
        </el-button>
        <el-button
          v-else
          type="primary"
          :disabled="!question.trim()"
          class="composer-send"
          @click="send"
        >
          发送
        </el-button>
      </div>
    </section>
  </div>
</template>
