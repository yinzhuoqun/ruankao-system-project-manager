<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import { fetchChapters, fetchDocuments, fetchMeta, fetchStudyHome } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type {
  ChapterCard,
  DocumentSummary,
  MetaResponse,
  PartGroup,
  StudyHomeOut,
} from '@/types'

const router = useRouter()
const loading = ref(true)
const parts = ref<PartGroup[]>([])
const documents = ref<DocumentSummary[]>([])
const meta = ref<MetaResponse | null>(null)
const studyHome = ref<StudyHomeOut | null>(null)
// 游客可浏览知识地图，但个人学习数据仅在登录后加载
const loggedIn = ref(Boolean(localStorage.getItem('rk_token')))
const keyword = ref('')

const continueDoc = computed(() => studyHome.value?.continue_document ?? null)
const continuePercent = computed(() => {
  const ratio = Math.min(1, Math.max(0, continueDoc.value?.document_ratio ?? 0))
  return ratio > 0 ? Math.max(1, Math.round(ratio * 100)) : 0
})
const continueDone = computed(() => (continueDoc.value?.document_ratio ?? 0) >= 0.95)
const continueEyebrow = computed(() => {
  if (continueDone.value) return '已学完 · 推荐复习'
  return continuePercent.value > 0 ? '继续学习' : '开始学习'
})
const continueButtonLabel = computed(() => {
  if (continueDone.value) return '查看文档'
  return continuePercent.value > 0 ? '继续学习' : '开始学习'
})

const docGroups = computed(() => {
  const groups = [
    { key: 'special', title: '专项冲刺', desc: '案例计算、论文专项与全真模考', docs: [] as DocumentSummary[] },
    { key: 'reference', title: '参考资料', desc: '考点速记、答题模板、论文范文、计算专题与法规', docs: [] as DocumentSummary[] },
    { key: 'comparison', title: '知识点对比', desc: '易混淆概念对比辨析', docs: [] as DocumentSummary[] },
    { key: 'plan', title: '学习计划', desc: '32 天学习路线与每周安排', docs: [] as DocumentSummary[] },
  ]
  for (const doc of documents.value) {
    const group = groups.find((g) => g.key === doc.category)
    if (group) group.docs.push(doc)
  }
  return groups.filter((g) => g.docs.length > 0)
})

function formatNumber(n: number | undefined) {
  return (n ?? 0).toLocaleString('zh-CN')
}

function stars(n: number) {
  return '★'.repeat(n) + '☆'.repeat(Math.max(0, 3 - n))
}

function dayRange(ch: ChapterCard) {
  if (ch.day_from == null) return ''
  if (ch.day_to == null || ch.day_to === ch.day_from) return `Day ${ch.day_from}`
  return `Day ${ch.day_from}–${ch.day_to}`
}

function chapterPercent(ch: ChapterCard) {
  const ratio = Math.min(1, Math.max(0, ch.progress_ratio || 0))
  return ratio > 0 ? Math.max(1, Math.round(ratio * 100)) : 0
}

function chapterStatus(ch: ChapterCard) {
  if (ch.completed) return '已学完'
  if (ch.progress_ratio > 0) return `已学 ${chapterPercent(ch)}%`
  return '未开始'
}

function formatStudyDuration(seconds: number) {
  if (!seconds || seconds < 60) return seconds ? `${seconds} 秒` : '0 分钟'
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `${hours} 小时 ${rest} 分钟` : `${hours} 小时`
}

function formatRelativeTime(value: string | null) {
  if (!value) return ''
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const time = new Date(normalized).getTime()
  if (Number.isNaN(time)) return ''
  const diff = Date.now() - time
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < 24 * 60 * 60 * 1000) return `${Math.floor(diff / 3600000)} 小时前`
  if (diff < 7 * 24 * 60 * 60 * 1000) return `${Math.floor(diff / 86400000)} 天前`
  return new Date(normalized).toLocaleDateString('zh-CN')
}

async function loadStudyHome() {
  try {
    studyHome.value = await fetchStudyHome()
  } catch {
    studyHome.value = null
  }
}

function openSearch() {
  const q = keyword.value.trim()
  router.push(q ? { path: '/search', query: { q } } : '/search')
}

onMounted(async () => {
  if (loggedIn.value) void loadStudyHome()
  try {
    const [chaptersRes, docsRes, metaRes] = await Promise.all([
      fetchChapters(),
      fetchDocuments(),
      fetchMeta(),
    ])
    parts.value = chaptersRes.parts
    documents.value = docsRes
    meta.value = metaRes
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载知识库失败'))
  } finally {
    loading.value = false
  }
})
</script>

<template>
  <div class="home-page">
    <section class="hero">
      <div class="hero-eyebrow">信息系统项目管理师 · 第 4 版</div>
      <h1 class="hero-title">把 24 章知识点，装进一个可搜索的知识库</h1>
      <p class="hero-desc">
        浏览每日学习内容、参考资料与易混淆概念对比；支持关键词 + 语义混合检索，也可以直接向 AI 提问并跳回原文。
      </p>
      <div class="hero-search">
        <el-input
          v-model="keyword"
          size="large"
          placeholder="搜索知识点，例如：项目章程、挣值分析、配置库三层次"
          clearable
          @keyup.enter="openSearch"
        >
          <template #prefix>
            <el-icon><Search /></el-icon>
          </template>
        </el-input>
        <el-button type="primary" size="large" @click="openSearch">搜索</el-button>
      </div>
      <div class="hero-stats">
        <div class="stat">
          <div class="stat-num">{{ formatNumber(meta?.chapter_count) }}</div>
          <div class="stat-label">章节</div>
        </div>
        <div class="stat">
          <div class="stat-num">{{ formatNumber(meta?.section_count) }}</div>
          <div class="stat-label">知识点小节</div>
        </div>
        <div class="stat">
          <div class="stat-num">{{ formatNumber(meta?.highlight_count) }}</div>
          <div class="stat-label">口诀 / 考点 / 易错</div>
        </div>
        <div class="stat">
          <div class="stat-num">{{ formatNumber(meta?.document_count) }}</div>
          <div class="stat-label">文档</div>
        </div>
      </div>
    </section>

    <section v-if="!loggedIn" class="continue-card guest-banner">
      <div class="continue-main">
        <span class="continue-eyebrow">游客浏览模式</span>
        <h2 class="continue-title">登录后解锁完整学习功能</h2>
        <div class="continue-meta">
          记录阅读进度、在线练习自动判分与错题本、笔记、AI 问答、学习排行榜
        </div>
      </div>
      <div class="continue-side">
        <router-link to="/login" class="continue-btn">
          登录 / 注册
          <el-icon><ArrowRight /></el-icon>
        </router-link>
      </div>
    </section>

    <section v-if="continueDoc && studyHome" class="continue-card">
      <div class="continue-main">
        <span class="continue-eyebrow">{{ continueEyebrow }}</span>
        <h2 class="continue-title">{{ continueDoc.title }}</h2>
        <div class="continue-meta">
          <span v-if="continueDoc.chapter_code">
            {{ continueDoc.chapter_code }} {{ continueDoc.chapter_title }}
          </span>
          <span v-if="continueDoc.day">Day {{ continueDoc.day }}</span>
          <span v-if="continueDoc.updated_at">
            上次学习：{{ formatRelativeTime(continueDoc.updated_at) }}
          </span>
          <span v-else>还没有学习记录，从第一篇开始吧</span>
        </div>
        <div class="continue-progress">
          <div class="progress-track">
            <div class="progress-fill" :style="{ width: `${continuePercent}%` }"></div>
          </div>
          <span class="continue-progress-text">{{ continuePercent }}%</span>
        </div>
      </div>
      <div class="continue-side">
        <router-link :to="`/documents/${continueDoc.document_id}`" class="continue-btn">
          {{ continueButtonLabel }}
          <el-icon><ArrowRight /></el-icon>
        </router-link>
        <div class="continue-stats">
          <span>今日 <strong>{{ formatStudyDuration(studyHome.today_seconds) }}</strong></span>
          <span>连续 <strong>{{ studyHome.streak_days }}</strong> 天</span>
          <span>
            已学完
            <strong>{{ studyHome.completed_document_count }}/{{ studyHome.learning_document_count }}</strong>
            篇
          </span>
        </div>
      </div>
    </section>

    <el-skeleton v-if="loading" :rows="8" animated class="page-loading" />

    <template v-else>
      <section v-for="part in parts" :key="part.name" class="section-block">
        <div class="section-head">
          <h2 class="section-title">{{ part.name }}</h2>
          <span class="section-sub">{{ part.chapters.length }} 章</span>
        </div>
        <div class="chapter-grid">
          <div
            v-for="ch in part.chapters"
            :key="ch.id"
            class="chapter-card"
            :class="{ 'is-done': ch.completed, 'is-reading': !ch.completed && ch.progress_ratio > 0 }"
          >
            <router-link
              :to="ch.document_id ? `/documents/${ch.document_id}` : `/chapters/${encodeURIComponent(ch.code)}`"
              class="chapter-card-main"
            >
              <div class="chapter-top">
                <span class="chapter-code">{{ ch.code }}</span>
                <span class="chapter-stars" :class="{ high: ch.importance >= 3 }">{{ stars(ch.importance) }}</span>
              </div>
              <div class="chapter-title">{{ ch.title }}</div>
              <div class="chapter-meta">
                <span v-if="dayRange(ch)">{{ dayRange(ch) }}</span>
                <span>{{ ch.section_count }} 个小节</span>
                <span v-if="ch.document_count > 1">{{ ch.document_count }} 篇内容</span>
              </div>
              <div v-if="loggedIn && ch.document_id" class="chapter-progress">
                <div class="progress-track">
                  <div
                    class="progress-fill"
                    :class="{ done: ch.completed }"
                    :style="{ width: `${chapterPercent(ch)}%` }"
                  ></div>
                </div>
                <span
                  class="chapter-progress-text"
                  :class="{ reading: !ch.completed && ch.progress_ratio > 0, done: ch.completed }"
                >
                  {{ chapterStatus(ch) }}
                </span>
              </div>
            </router-link>
            <div class="chapter-links">
              <router-link
                v-if="ch.document_id"
                :to="`/documents/${ch.document_id}`"
                class="chapter-link primary"
              >
                进入学习
              </router-link>
              <router-link
                :to="`/chapters/${encodeURIComponent(ch.code)}`"
                class="chapter-link"
              >
                考点速记
              </router-link>
            </div>
          </div>
        </div>
      </section>

      <section v-for="group in docGroups" :key="group.key" class="section-block">
        <div class="section-head">
          <h2 class="section-title">{{ group.title }}</h2>
          <span class="section-sub">{{ group.desc }}</span>
        </div>
        <div class="doc-grid">
          <router-link
            v-for="doc in group.docs"
            :key="doc.id"
            :to="`/documents/${doc.id}`"
            class="doc-card"
          >
            <span v-if="doc.day" class="doc-badge">Day {{ doc.day }}</span>
            <div class="doc-card-title">{{ doc.title }}</div>
            <div class="doc-card-meta">{{ doc.section_count }} 个小节</div>
          </router-link>
        </div>
      </section>
    </template>
  </div>
</template>
