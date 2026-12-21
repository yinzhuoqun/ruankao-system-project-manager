<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchChapters, fetchHighlights } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { ChapterCard, HighlightOut } from '@/types'
import { renderHighlight } from '@/utils/markdown'

const TYPES = ['全部', '口诀', '考点', '易错', '辨析', '公式']
const PAGE_SIZE = 120

const activeType = ref('全部')
const chapter = ref('')
const chapters = ref<ChapterCard[]>([])
const items = ref<HighlightOut[]>([])
const total = ref(0)
const loading = ref(false)

const chapterOptions = computed(() =>
  chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
)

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

async function load(reset = true) {
  loading.value = true
  try {
    const res = await fetchHighlights({
      type: activeType.value === '全部' ? undefined : activeType.value,
      chapter: chapter.value || undefined,
      limit: PAGE_SIZE,
      offset: reset ? 0 : items.value.length,
    })
    total.value = res.total
    items.value = reset ? res.items : [...items.value, ...res.items]
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载速记点失败'))
  } finally {
    loading.value = false
  }
}

watch([activeType, chapter], () => {
  void load(true)
})

onMounted(async () => {
  try {
    const res = await fetchChapters()
    chapters.value = res.parts.flatMap((part) => part.chapters)
  } catch {
    // 忽略章节加载失败
  }
  await load(true)
})
</script>

<template>
  <div class="highlights-page">
    <section class="highlights-head">
      <h1>速记卡片</h1>
      <p>把散落在学习内容里的口诀、考点、易错点、辨析和公式集中起来，考前快速过一遍</p>
      <div class="hl-filter-row">
        <div class="type-pills">
          <button
            v-for="type in TYPES"
            :key="type"
            class="type-pill"
            :class="{ active: activeType === type }"
            @click="activeType = type"
          >
            {{ type }}
          </button>
        </div>
        <el-select v-model="chapter" clearable placeholder="全部章节" class="chapter-select">
          <el-option
            v-for="opt in chapterOptions"
            :key="opt.value"
            :label="opt.label"
            :value="opt.value"
          />
        </el-select>
      </div>
      <div class="hl-count">共 {{ total }} 条</div>
    </section>

    <div v-if="loading && !items.length" class="page-loading">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else class="hl-grid">
      <article v-for="item in items" :key="item.id" class="hl-card">
        <div class="hl-card-head">
          <span class="hl-badge" :class="`hl-${typeClass(item.type)}`">{{ item.type }}</span>
          <router-link
            class="hl-card-source"
            :to="`/documents/${item.document_id}#sec-${item.section_id}`"
          >
            {{ item.document_title || '查看原文' }} →
          </router-link>
        </div>
        <div class="hl-card-text" v-html="cleanHighlight(item.content)"></div>
      </article>
    </div>

    <el-empty v-if="!loading && !items.length" description="暂无速记点" />

    <div v-if="items.length < total" class="load-more">
      <el-button :loading="loading" @click="load(false)">加载更多（{{ items.length }} / {{ total }}）</el-button>
    </div>
  </div>
</template>
