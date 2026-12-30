<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { fetchChapters, searchKnowledge } from '@/api'
import { apiErrorMessage } from '@/api/http'
import { escapeHtml, stripMarkdown } from '@/utils/markdown'
import type { ChapterCard, SearchResponse } from '@/types'

const route = useRoute()
const router = useRouter()

const q = ref('')
const mode = ref<'hybrid' | 'keyword' | 'semantic'>('hybrid')
const chapter = ref('')
const advancedOpen = ref(false)
const loading = ref(false)
const searched = ref(false)
const result = ref<SearchResponse | null>(null)
const chapters = ref<ChapterCard[]>([])
const searchInputRef = ref<{ focus: () => void } | null>(null)
const history = ref<string[]>([])

const HISTORY_LIMIT = 8
const suggestions = ['项目章程', '挣值分析 EVM', '配置库三层次', '风险应对策略', '变更管理流程', '质量七工具']

const chapterOptions = computed(() =>
  chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
)

const modeLabel = computed(() => {
  if (mode.value === 'keyword') return '关键词检索'
  if (mode.value === 'semantic') return '语义检索'
  return '混合检索'
})

function historyKey() {
  let name = 'guest'
  try {
    name = JSON.parse(localStorage.getItem('rk_user') || '{}').username || 'guest'
  } catch {
    name = 'guest'
  }
  return `rk_search_history_${name}`
}

function loadHistory() {
  try {
    const raw = localStorage.getItem(historyKey())
    const parsed = raw ? JSON.parse(raw) : []
    history.value = Array.isArray(parsed) ? parsed.filter((item) => typeof item === 'string') : []
  } catch {
    history.value = []
  }
}

function rememberQuery(query: string) {
  const next = [query, ...history.value.filter((item) => item !== query)].slice(0, HISTORY_LIMIT)
  history.value = next
  try {
    localStorage.setItem(historyKey(), JSON.stringify(next))
  } catch {
    // 忽略本地存储异常
  }
}

function clearHistory() {
  history.value = []
  try {
    localStorage.removeItem(historyKey())
  } catch {
    // 忽略本地存储异常
  }
}

function focusSearch() {
  searchInputRef.value?.focus()
}

function escapeRegExp(text: string) {
  return text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

function highlightSnippet(snippet: string): string {
  const escaped = escapeHtml(stripMarkdown(snippet))
  const query = q.value.trim()
  if (!query) return escaped
  const terms = new Set<string>()
  for (const part of query.split(/[\s,，。？?！!、；;：:]+/)) {
    if (part.length < 2) continue
    terms.add(part)
    if (/[\u4e00-\u9fff]/.test(part) && part.length >= 3) {
      for (let i = 0; i < part.length - 1; i += 1) {
        terms.add(part.slice(i, i + 2))
      }
    }
  }
  const sorted = Array.from(terms).sort((a, b) => b.length - a.length)
  if (!sorted.length) return escaped
  const pattern = new RegExp(
    `(${sorted.map((term) => escapeRegExp(escapeHtml(term))).join('|')})`,
    'gi',
  )
  return escaped.replace(pattern, '<mark>$1</mark>')
}

async function runSearch() {
  const query = q.value.trim()
  if (!query) {
    result.value = null
    searched.value = false
    router.replace({ path: '/search' })
    return
  }
  loading.value = true
  searched.value = true
  const queryParams: Record<string, string> = { q: query }
  if (mode.value !== 'hybrid') queryParams.mode = mode.value
  if (chapter.value) queryParams.chapter = chapter.value
  router.replace({ path: '/search', query: queryParams })
  try {
    result.value = await searchKnowledge({
      q: query,
      mode: mode.value,
      chapter: chapter.value || undefined,
      limit: 15,
    })
    rememberQuery(query)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '搜索失败'))
    result.value = null
  } finally {
    loading.value = false
  }
}

function pickSuggestion(text: string) {
  q.value = text
  void runSearch()
}

function askAi() {
  const text = q.value.trim() || result.value?.query || ''
  router.push({ path: '/qa', query: text ? { q: text } : {} })
}

function onGlobalKeydown(event: KeyboardEvent) {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault()
    focusSearch()
  }
}

watch([mode, chapter], () => {
  if (q.value.trim() && searched.value) void runSearch()
})

onMounted(async () => {
  loadHistory()
  window.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('focus-search', focusSearch as EventListener)

  q.value = typeof route.query.q === 'string' ? route.query.q : ''
  if (
    typeof route.query.mode === 'string' &&
    ['hybrid', 'keyword', 'semantic'].includes(route.query.mode)
  ) {
    mode.value = route.query.mode as 'hybrid' | 'keyword' | 'semantic'
    if (mode.value !== 'hybrid') advancedOpen.value = true
  }
  if (typeof route.query.chapter === 'string') chapter.value = route.query.chapter
  try {
    const res = await fetchChapters()
    chapters.value = res.parts.flatMap((part) => part.chapters)
  } catch {
    // 忽略章节加载失败
  }
  if (q.value.trim()) void runSearch()
  if (route.query.focus === '1') {
    await nextTick()
    focusSearch()
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onGlobalKeydown)
  window.removeEventListener('focus-search', focusSearch as EventListener)
})
</script>

<template>
  <div class="search-page">
    <section class="search-hero">
      <h1>知识库搜索</h1>
      <p>输入关键词或一句话问题，默认在 24 章内容中做混合检索（全文匹配 + 语义召回）</p>
      <div class="search-box">
        <el-input
          ref="searchInputRef"
          v-model="q"
          size="large"
          placeholder="输入关键词或一句话问题，例如：什么是应急储备和管理储备的区别"
          clearable
          @keyup.enter="runSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button type="primary" size="large" :loading="loading" @click="runSearch">搜索</el-button>
      </div>
      <div class="search-filters">
        <el-select v-model="chapter" size="small" clearable placeholder="全部章节" class="chapter-select">
          <el-option
            v-for="opt in chapterOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
        <button type="button" class="search-advanced-toggle" @click="advancedOpen = !advancedOpen">
          高级选项
          <el-icon class="search-advanced-arrow" :class="{ open: advancedOpen }">
            <ArrowDown />
          </el-icon>
        </button>
        <span class="search-shortcut-hint">Ctrl K 快速聚焦搜索框</span>
      </div>
      <div v-if="advancedOpen" class="search-advanced-row">
        <el-radio-group v-model="mode" size="small">
          <el-radio-button value="hybrid">混合检索</el-radio-button>
          <el-radio-button value="keyword">关键词</el-radio-button>
          <el-radio-button value="semantic">语义</el-radio-button>
        </el-radio-group>
        <span class="search-advanced-hint">
          多数情况用混合检索即可；关键词更精确，语义更适合换一种说法提问
        </span>
      </div>
    </section>

    <div v-if="loading" class="page-loading">
      <el-skeleton :rows="5" animated />
    </div>

    <template v-else-if="searched && result">
      <div class="search-summary">
        <template v-if="result.truncated">
          显示最相关的 <strong>{{ result.total }}</strong> 条结果
          <span class="search-summary-hint">· 结果较多，可补充关键词缩小范围</span>
        </template>
        <template v-else>
          共找到 <strong>{{ result.total }}</strong> 条结果
        </template>
        <span v-if="result.query">· 关键词「{{ result.query }}」</span>
        <span class="search-summary-mode">· {{ modeLabel }}</span>
      </div>
      <div class="result-list">
        <router-link
          v-for="item in result.results"
          :key="item.chunk_id"
          :to="`/documents/${item.document_id}#sec-${item.section_id}`"
          class="result-card"
        >
          <div class="result-breadcrumb">
            <span v-if="item.chapter_code" class="result-chapter">{{ item.chapter_code }} {{ item.chapter_title }}</span>
            <span class="result-section">{{ item.breadcrumb }}</span>
          </div>
          <div class="result-snippet" v-html="highlightSnippet(item.snippet)"></div>
          <div class="result-foot">
            <span>{{ item.document_title }}</span>
            <span class="result-open">查看原文 →</span>
          </div>
        </router-link>

        <div v-if="!result.results.length" class="search-empty">
          <div class="search-empty-title">没有找到相关内容</div>
          <p>换个说法再试，或让 AI 基于知识库直接回答你的问题。</p>
          <div class="search-empty-actions">
            <el-button type="primary" @click="askAi">直接问 AI</el-button>
            <el-button @click="advancedOpen = true">切换检索方式</el-button>
          </div>
        </div>
      </div>
    </template>

    <div v-else-if="!searched" class="search-suggest">
      <template v-if="history.length">
        <div class="suggest-title">
          最近搜索
          <button type="button" class="clear-history" @click="clearHistory">清空</button>
        </div>
        <div class="suggestion-list">
          <button
            v-for="item in history"
            :key="`h-${item}`"
            class="suggestion history"
            @click="pickSuggestion(item)"
          >
            {{ item }}
          </button>
        </div>
      </template>
      <div class="suggest-title suggest-title-second">试试这些关键词</div>
      <div class="suggestion-list">
        <button v-for="item in suggestions" :key="item" class="suggestion" @click="pickSuggestion(item)">
          {{ item }}
        </button>
      </div>
    </div>
  </div>
</template>
