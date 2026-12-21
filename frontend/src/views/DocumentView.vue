<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage } from 'element-plus'

import { fetchDocument } from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import type { DocumentDetail } from '@/types'
import { renderHighlight } from '@/utils/markdown'

const route = useRoute()
const loading = ref(true)
const detail = ref<DocumentDetail | null>(null)
const activeSectionId = ref<number | null>(null)
const activeType = ref('全部')
const outlineRef = ref<HTMLElement | null>(null)

const HIGHLIGHT_TYPES = ['口诀', '考点', '易错', '辨析', '公式']

const availableTypes = computed(() => {
  const present = new Set((detail.value?.highlights || []).map((item) => item.type))
  return ['全部', ...HIGHLIGHT_TYPES.filter((type) => present.has(type))]
})

const filteredHighlights = computed(() => {
  const list = detail.value?.highlights || []
  if (activeType.value === '全部') return list
  return list.filter((item) => item.type === activeType.value)
})

function typeClass(type: string) {
  const map: Record<string, string> = {
    口诀: 'mnemonic',
    考点: 'exam',
    易错: 'pitfall',
    辨析: 'compare',
    公式: 'formula',
  }
  return map[type] || 'note'
}

function cleanHighlight(text: string) {
  return renderHighlight(text)
}

function scrollToSection(sectionId: number, smooth = true) {
  const el = document.getElementById(`sec-${sectionId}`)
  if (el) el.scrollIntoView({ behavior: smooth ? 'smooth' : 'auto', block: 'start' })
}

let observer: IntersectionObserver | null = null

function setupObserver() {
  observer?.disconnect()
  const sections = Array.from(document.querySelectorAll<HTMLElement>('.doc-section'))
  if (!sections.length) return
  observer = new IntersectionObserver(
    (entries) => {
      const visible = entries.filter((entry) => entry.isIntersecting)
      if (!visible.length) return
      const top = visible[0].target as HTMLElement
      const id = Number(top.id.replace('sec-', ''))
      if (!Number.isNaN(id)) activeSectionId.value = id
    },
    { rootMargin: '-90px 0px -65% 0px', threshold: 0 },
  )
  sections.forEach((el) => observer?.observe(el))
}

async function scrollToHash(smooth = false) {
  const hash = route.hash
  if (!hash || !hash.startsWith('#sec-')) return
  const id = Number(hash.replace('#sec-', ''))
  if (Number.isNaN(id)) return
  await nextTick()
  window.setTimeout(() => scrollToSection(id, smooth), 60)
}

async function load() {
  loading.value = true
  detail.value = null
  try {
    detail.value = await fetchDocument(String(route.params.id))
    activeType.value = '全部'
    activeSectionId.value = null
    await nextTick()
    setupObserver()
    await scrollToHash(false)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载文档失败'))
  } finally {
    loading.value = false
  }
}

watch(() => route.params.id, load)
watch(
  () => route.hash,
  () => {
    if (detail.value) void scrollToHash(true)
  },
)
watch(activeSectionId, async (id) => {
  const container = outlineRef.value
  if (id == null || !container) return
  await nextTick()
  const item = container.querySelector<HTMLElement>(`a[href="#sec-${id}"]`)
  if (!item) return
  const itemRect = item.getBoundingClientRect()
  const containerRect = container.getBoundingClientRect()
  if (itemRect.top < containerRect.top + 8) {
    container.scrollTop += itemRect.top - containerRect.top - 8
  } else if (itemRect.bottom > containerRect.bottom - 8) {
    container.scrollTop += itemRect.bottom - containerRect.bottom + 8
  }
})
onMounted(load)
onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <div class="doc-page">
    <el-skeleton v-if="loading" :rows="12" animated class="page-loading doc-loading" />

    <template v-else-if="detail">
      <aside ref="outlineRef" class="doc-outline">
        <div class="aside-sticky">
          <div class="aside-title">目录</div>
          <nav class="outline-nav">
            <a
              v-for="sec in detail.sections"
              :key="sec.id"
              :href="`#sec-${sec.id}`"
              class="outline-item"
              :class="[`level-${Math.min(Math.max(sec.level, 2), 4)}`, { active: activeSectionId === sec.id }]"
              @click.prevent="scrollToSection(sec.id)"
            >
              {{ sec.title }}
            </a>
          </nav>
        </div>
      </aside>

      <article class="doc-article">
        <div class="crumbs">
          <router-link to="/">知识地图</router-link>
          <span class="sep">/</span>
          <router-link
            v-if="detail.document.chapter_code"
            :to="`/chapters/${encodeURIComponent(detail.document.chapter_code)}`"
          >
            {{ detail.document.chapter_code }} {{ detail.document.chapter_title }}
          </router-link>
          <span v-else>资料</span>
          <span class="sep">/</span>
          <span class="current">{{ detail.document.title }}</span>
        </div>

        <header class="doc-head">
          <h1>{{ detail.document.title }}</h1>
          <div class="doc-meta">
            <el-tag v-if="detail.document.day" effect="plain" round>Day {{ detail.document.day }}</el-tag>
            <el-tag v-if="detail.document.chapter_code" type="success" effect="plain" round>
              {{ detail.document.chapter_code }} {{ detail.document.chapter_title }}
            </el-tag>
            <span class="meta-text">{{ detail.sections.length }} 个小节</span>
            <span class="meta-text">{{ detail.highlights.length }} 条速记</span>
          </div>
        </header>

        <MarkdownView v-if="detail.intro_md" :source="detail.intro_md" class="doc-intro" />

        <section
          v-for="sec in detail.sections"
          :id="`sec-${sec.id}`"
          :key="sec.id"
          class="doc-section"
        >
          <component :is="`h${Math.min(Math.max(sec.level, 2), 4)}`" class="section-heading">
            {{ sec.title }}
          </component>
          <MarkdownView v-if="sec.content_md && sec.content_md.trim()" :source="sec.content_md" />
        </section>

        <nav class="doc-pager">
          <router-link
            v-if="detail.prev_document"
            :to="`/documents/${detail.prev_document.id}`"
            class="pager-link"
          >
            <span class="pager-label">上一篇</span>
            <span class="pager-title">{{ detail.prev_document.title }}</span>
          </router-link>
          <span v-else />
          <router-link
            v-if="detail.next_document"
            :to="`/documents/${detail.next_document.id}`"
            class="pager-link next"
          >
            <span class="pager-label">下一篇</span>
            <span class="pager-title">{{ detail.next_document.title }}</span>
          </router-link>
        </nav>
      </article>

      <aside class="doc-highlights">
        <div class="aside-sticky">
          <div class="aside-title">速记点</div>
          <div class="hl-tabs">
            <button
              v-for="type in availableTypes"
              :key="type"
              class="hl-tab"
              :class="{ active: activeType === type }"
              @click="activeType = type"
            >
              {{ type }}
            </button>
          </div>
          <div class="hl-list">
            <button
              v-for="item in filteredHighlights"
              :key="item.id"
              class="hl-item"
              @click="scrollToSection(item.section_id)"
            >
              <span class="hl-badge" :class="`hl-${typeClass(item.type)}`">{{ item.type }}</span>
              <span class="hl-text" v-html="cleanHighlight(item.content)"></span>
            </button>
            <el-empty v-if="!filteredHighlights.length" description="本篇暂无速记点" :image-size="56" />
          </div>
        </div>
      </aside>
    </template>
  </div>
</template>
