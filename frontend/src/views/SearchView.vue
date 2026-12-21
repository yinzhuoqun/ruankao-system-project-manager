<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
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
const loading = ref(false)
const searched = ref(false)
const result = ref<SearchResponse | null>(null)
const chapters = ref<ChapterCard[]>([])

const suggestions = ['项目章程', '挣值分析 EVM', '配置库三层次', '风险应对策略', '变更管理流程', '质量七工具']

const chapterOptions = computed(() =>
  chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
)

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

watch([mode, chapter], () => {
  if (q.value.trim() && searched.value) void runSearch()
})

onMounted(async () => {
  q.value = typeof route.query.q === 'string' ? route.query.q : ''
  if (
    typeof route.query.mode === 'string' &&
    ['hybrid', 'keyword', 'semantic'].includes(route.query.mode)
  ) {
    mode.value = route.query.mode as 'hybrid' | 'keyword' | 'semantic'
  }
  if (typeof route.query.chapter === 'string') chapter.value = route.query.chapter
  try {
    const res = await fetchChapters()
    chapters.value = res.parts.flatMap((part) => part.chapters)
  } catch {
    // 忽略章节加载失败
  }
  if (q.value.trim()) void runSearch()
})
</script>

<template>
  <div class="search-page">
    <section class="search-hero">
      <h1>知识库搜索</h1>
      <p>混合检索 = 关键词全文匹配 + 向量语义召回，结果按小节聚合</p>
      <div class="search-box">
        <el-input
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
        <el-radio-group v-model="mode" size="small">
          <el-radio-button value="hybrid">混合检索</el-radio-button>
          <el-radio-button value="keyword">关键词</el-radio-button>
          <el-radio-button value="semantic">语义</el-radio-button>
        </el-radio-group>
        <el-select v-model="chapter" size="small" clearable placeholder="全部章节" class="chapter-select">
          <el-option
            v-for="opt in chapterOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>
    </section>

    <div v-if="loading" class="page-loading">
      <el-skeleton :rows="5" animated />
    </div>

    <template v-else-if="searched && result">
      <div class="search-summary">
        共找到 <strong>{{ result.total }}</strong> 条结果
        <span v-if="result.query">· 关键词「{{ result.query }}」</span>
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
        <el-empty v-if="!result.results.length" description="没有找到相关内容，换个关键词或试试语义检索" />
      </div>
    </template>

    <div v-else-if="!searched" class="search-suggest">
      <div class="suggest-title">试试这些关键词</div>
      <div class="suggestion-list">
        <button v-for="item in suggestions" :key="item" class="suggestion" @click="pickSuggestion(item)">
          {{ item }}
        </button>
      </div>
    </div>
  </div>
</template>
