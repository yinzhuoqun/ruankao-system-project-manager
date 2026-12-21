<script setup lang="ts">
import { onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'

import { fetchChapter } from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import type { ChapterDetail } from '@/types'

const route = useRoute()
const loading = ref(true)
const detail = ref<ChapterDetail | null>(null)

function stars(n: number) {
  return '★'.repeat(n) + '☆'.repeat(Math.max(0, 3 - n))
}

function dayRange() {
  const ch = detail.value?.chapter
  if (!ch || ch.day_from == null) return ''
  if (ch.day_to == null || ch.day_to === ch.day_from) return `Day ${ch.day_from}`
  return `Day ${ch.day_from}–${ch.day_to}`
}

async function load() {
  loading.value = true
  try {
    const code = String(route.params.code || '')
    detail.value = await fetchChapter(code)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载章节失败'))
    detail.value = null
  } finally {
    loading.value = false
  }
}

watch(() => route.params.code, load)
onMounted(load)
</script>

<template>
  <div class="chapter-page">
    <div class="crumbs">
      <router-link to="/">知识地图</router-link>
      <span class="sep">/</span>
      <span class="current">{{ detail?.chapter.code }} {{ detail?.chapter.title }}</span>
    </div>

    <el-skeleton v-if="loading" :rows="8" animated class="page-loading" />

    <template v-else-if="detail">
      <header class="chapter-hero">
        <div class="chapter-hero-main">
          <div class="chapter-hero-code">{{ detail.chapter.code }}</div>
          <div>
            <h1 class="chapter-hero-title">{{ detail.chapter.title }}</h1>
            <div class="chapter-hero-meta">
              <span class="chapter-stars" :class="{ high: detail.chapter.importance >= 3 }">
                {{ stars(detail.chapter.importance) }}
              </span>
              <span v-if="dayRange()">{{ dayRange() }}</span>
              <span>{{ detail.chapter.section_count }} 个小节</span>
              <span>{{ detail.part }}</span>
            </div>
          </div>
        </div>
      </header>

      <section v-if="detail.summary_md" class="summary-card">
        <div class="summary-head">
          <h2>高频考点速记</h2>
          <span>来自《24章高频考点速记》</span>
        </div>
        <MarkdownView :source="detail.summary_md" />
      </section>

      <section class="doc-list-block">
        <div class="section-head">
          <h2 class="section-title">学习内容</h2>
          <span class="section-sub">{{ detail.documents.length }} 篇</span>
        </div>
        <div class="doc-list">
          <router-link
            v-for="doc in detail.documents"
            :key="doc.id"
            :to="`/documents/${doc.id}`"
            class="doc-row"
          >
            <span class="doc-row-badge">{{ doc.day ? `Day ${doc.day}` : '文档' }}</span>
            <span class="doc-row-main">
              <span class="doc-row-title">{{ doc.title }}</span>
              <span class="doc-row-meta">{{ doc.section_count }} 个小节 · 约 {{ Math.round(doc.char_count / 1000) }} 千字</span>
            </span>
            <el-icon class="doc-row-arrow"><ArrowRight /></el-icon>
          </router-link>
          <el-empty v-if="!detail.documents.length" description="本章暂无学习内容" />
        </div>
      </section>
    </template>
  </div>
</template>
