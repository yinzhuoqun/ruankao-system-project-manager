<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import {
  clearHighlightMark,
  fetchChapters,
  fetchHighlightMarks,
  fetchHighlights,
  setHighlightMark,
} from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { ChapterCard, HighlightMarkStatus, HighlightOut } from '@/types'
import { renderHighlight } from '@/utils/markdown'

const TYPES = ['全部', '口诀', '考点', '易错', '辨析', '公式']
const PAGE_SIZE = 120
const DECK_PAGE_SIZE = 500

const mode = ref<'browse' | 'recite'>('browse')
// 游客可浏览与背诵，但不记录掌握状态
const loggedIn = ref(Boolean(localStorage.getItem('rk_token')))
const activeType = ref('全部')
const chapter = ref('')
const onlyUnclear = ref(false)
const chapters = ref<ChapterCard[]>([])
const items = ref<HighlightOut[]>([])
const total = ref(0)
const loading = ref(false)
const marks = ref<Record<number, HighlightMarkStatus>>({})
const markingId = ref<number | null>(null)

// 背诵模式
const deck = ref<HighlightOut[]>([])
const deckIndex = ref(0)
const deckLoading = ref(false)
const revealed = ref(false)
const finished = ref(false)
const sessionKnown = ref(0)
const sessionUnclear = ref(0)

const chapterOptions = computed(() =>
  chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
)

const knownCount = computed(
  () => Object.values(marks.value).filter((status) => status === 'known').length,
)
const unclearCount = computed(
  () => Object.values(marks.value).filter((status) => status === 'unclear').length,
)
const currentCard = computed<HighlightOut | null>(() => deck.value[deckIndex.value] || null)
const deckProgress = computed(() =>
  deck.value.length ? Math.round(((deckIndex.value + 1) / deck.value.length) * 100) : 0,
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

function sourceLink(item: HighlightOut) {
  return `/documents/${item.document_id}#sec-${item.section_id}`
}

function shuffle<T>(list: T[]): T[] {
  const arr = [...list]
  for (let i = arr.length - 1; i > 0; i -= 1) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[arr[i], arr[j]] = [arr[j], arr[i]]
  }
  return arr
}

async function loadMarks() {
  try {
    const list = await fetchHighlightMarks()
    const next: Record<number, HighlightMarkStatus> = {}
    for (const mark of list) next[mark.highlight_id] = mark.status
    marks.value = next
  } catch {
    // 掌握状态加载失败不阻塞浏览
  }
}

async function load(reset = true) {
  loading.value = true
  try {
    const res = await fetchHighlights({
      type: activeType.value === '全部' ? undefined : activeType.value,
      chapter: chapter.value || undefined,
      mark_status: onlyUnclear.value ? 'unclear' : undefined,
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

async function loadDeck() {
  deckLoading.value = true
  finished.value = false
  revealed.value = false
  try {
    const all: HighlightOut[] = []
    let offset = 0
    for (;;) {
      const res = await fetchHighlights({
        type: activeType.value === '全部' ? undefined : activeType.value,
        chapter: chapter.value || undefined,
        mark_status: onlyUnclear.value ? 'unclear' : undefined,
        limit: DECK_PAGE_SIZE,
        offset,
      })
      all.push(...res.items)
      offset += res.items.length
      if (!res.items.length || offset >= res.total) break
    }
    deck.value = shuffle(all)
    deckIndex.value = 0
    sessionKnown.value = 0
    sessionUnclear.value = 0
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载背诵卡片失败'))
    deck.value = []
  } finally {
    deckLoading.value = false
  }
}

async function markItem(item: HighlightOut, status: HighlightMarkStatus): Promise<boolean> {
  if (!loggedIn.value) return false
  if (markingId.value !== null) return false
  markingId.value = item.id
  try {
    if (marks.value[item.id] === status) {
      // 再次点击同一状态视为取消标记
      await clearHighlightMark(item.id)
      const next = { ...marks.value }
      delete next[item.id]
      marks.value = next
    } else {
      await setHighlightMark(item.id, status)
      marks.value = { ...marks.value, [item.id]: status }
      if (mode.value === 'browse' && onlyUnclear.value && status === 'known') {
        items.value = items.value.filter((row) => row.id !== item.id)
        total.value = Math.max(0, total.value - 1)
      }
    }
    return true
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存掌握状态失败'))
    return false
  } finally {
    markingId.value = null
  }
}

function nextCard() {
  if (deckIndex.value < deck.value.length - 1) {
    deckIndex.value += 1
    revealed.value = false
  } else {
    finished.value = true
  }
}

function prevCard() {
  if (deckIndex.value > 0) {
    deckIndex.value -= 1
    revealed.value = false
  }
}

function toggleReveal() {
  if (!currentCard.value) return
  revealed.value = !revealed.value
}

async function reciteMark(status: HighlightMarkStatus) {
  const item = currentCard.value
  if (!item) return
  if (marks.value[item.id] === status) {
    // 已是同一状态：直接进入下一张，只累计本轮统计
    if (status === 'known') sessionKnown.value += 1
    else sessionUnclear.value += 1
    nextCard()
    return
  }
  const ok = await markItem(item, status)
  if (!ok) return
  if (status === 'known') sessionKnown.value += 1
  else sessionUnclear.value += 1
  nextCard()
}

function switchMode(next: 'browse' | 'recite') {
  if (mode.value === next) return
  mode.value = next
  if (next === 'recite') void loadDeck()
  else void load(true)
}

function onKeydown(event: KeyboardEvent) {
  if (mode.value !== 'recite' || finished.value || !currentCard.value) return
  const target = event.target as HTMLElement | null
  const tag = target?.tagName || ''
  if (['INPUT', 'TEXTAREA', 'SELECT', 'BUTTON'].includes(tag)) return
  if (event.code === 'Space' || event.key === 'Enter') {
    event.preventDefault()
    toggleReveal()
    return
  }
  if (!revealed.value) return
  if (!loggedIn.value && (event.key === '1' || event.key === '2')) return
  if (event.key === '1') {
    event.preventDefault()
    void reciteMark('unclear')
  } else if (event.key === '2') {
    event.preventDefault()
    void reciteMark('known')
  } else if (event.key === 'ArrowRight') {
    event.preventDefault()
    nextCard()
  } else if (event.key === 'ArrowLeft') {
    event.preventDefault()
    prevCard()
  }
}

watch([activeType, chapter, onlyUnclear], () => {
  if (mode.value === 'recite') void loadDeck()
  else void load(true)
})

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  if (loggedIn.value) void loadMarks()
  try {
    const res = await fetchChapters()
    chapters.value = res.parts.flatMap((part) => part.chapters)
  } catch {
    // 忽略章节加载失败
  }
  await load(true)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <div class="highlights-page">
    <section class="highlights-head">
      <div class="highlights-head-top">
        <div>
          <h1>速记卡片</h1>
          <p>把散落在学习内容里的口诀、考点、易错点、辨析和公式集中起来，考前快速过一遍</p>
        </div>
        <div class="hl-mode-switch">
          <button
            class="type-pill"
            :class="{ active: mode === 'browse' }"
            @click="switchMode('browse')"
          >
            浏览
          </button>
          <button
            class="type-pill"
            :class="{ active: mode === 'recite' }"
            @click="switchMode('recite')"
          >
            背诵模式
          </button>
        </div>
      </div>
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
      <div class="hl-meta-row">
        <span class="hl-count">共 {{ total }} 条</span>
        <button
          v-if="loggedIn"
          type="button"
          class="hl-mark-filter"
          :class="{ active: onlyUnclear }"
          @click="onlyUnclear = !onlyUnclear"
        >
          只看不熟（{{ unclearCount }}）
        </button>
        <span v-if="loggedIn" class="hl-mark-stats">已掌握 {{ knownCount }} · 不熟 {{ unclearCount }}</span>
        <span v-else class="hl-mark-stats">登录后可标记「已掌握 / 不熟」并支持只看不熟</span>
      </div>
    </section>

    <section v-if="mode === 'recite'" class="recite-panel">
      <div v-if="deckLoading" class="page-loading">
        <el-skeleton :rows="5" animated />
      </div>

      <div v-else-if="!deck.length" class="recite-empty">
        <div class="recite-empty-title">当前筛选下没有可背诵的速记点</div>
        <p>换个类型或章节，或关闭「只看不熟」后再试。</p>
        <el-button @click="switchMode('browse')">返回浏览</el-button>
      </div>

      <div v-else-if="finished" class="recite-empty">
        <div class="recite-empty-title">本轮背诵完成</div>
        <p>
          共 {{ deck.length }} 张，已掌握 {{ sessionKnown }} 张，不熟 {{ sessionUnclear }} 张
        </p>
        <div class="recite-done-actions">
          <el-button type="primary" @click="loadDeck">再来一轮</el-button>
          <el-button @click="switchMode('browse')">返回浏览</el-button>
        </div>
      </div>

      <template v-else-if="currentCard">
        <div class="recite-top">
          <span>第 {{ deckIndex + 1 }} / {{ deck.length }} 张</span>
          <span v-if="marks[currentCard.id]" class="recite-mark-state">
            当前标记：{{ marks[currentCard.id] === 'known' ? '已掌握' : '不熟' }}
          </span>
        </div>
        <div class="recite-progress">
          <div class="recite-progress-fill" :style="{ width: `${deckProgress}%` }"></div>
        </div>

        <div class="recite-card" :class="{ revealed }" @click="toggleReveal">
          <div class="recite-head">
            <span class="hl-badge" :class="`hl-${typeClass(currentCard.type)}`">
              {{ currentCard.type }}
            </span>
            <router-link
              class="recite-source"
              :to="sourceLink(currentCard)"
              @click.stop
            >
              {{ currentCard.document_title || '查看原文' }} →
            </router-link>
          </div>
          <div v-if="currentCard.breadcrumb" class="recite-breadcrumb">
            {{ currentCard.breadcrumb }}
          </div>
          <div class="recite-prompt">回忆这条「{{ currentCard.type }}」的具体内容</div>
          <div v-if="revealed" class="hl-card-text recite-answer" v-html="cleanHighlight(currentCard.content)"></div>
          <div v-else class="recite-cover">点击卡片或按空格显示答案</div>
        </div>

        <div class="recite-actions">
          <el-button :disabled="deckIndex === 0" @click="prevCard">上一张</el-button>
          <el-button v-if="!revealed" type="primary" @click="revealed = true">显示答案</el-button>
          <template v-else-if="loggedIn">
            <el-button class="recite-btn-unclear" @click="reciteMark('unclear')">不熟 (1)</el-button>
            <el-button type="primary" @click="reciteMark('known')">已掌握 (2)</el-button>
          </template>
          <el-button v-else type="primary" @click="nextCard">下一张</el-button>
          <el-button
            v-if="loggedIn"
            :disabled="deckIndex >= deck.length - 1"
            @click="nextCard"
          >
            下一张
          </el-button>
        </div>
        <div class="recite-tip">
          <template v-if="loggedIn">空格 显示答案 · 1 不熟 · 2 已掌握 · ← → 切换卡片</template>
          <template v-else>空格 显示答案 · ← → 切换卡片 · 登录后可标记掌握状态</template>
        </div>
      </template>
    </section>

    <template v-else>
      <div v-if="loading && !items.length" class="page-loading">
        <el-skeleton :rows="6" animated />
      </div>

      <div v-else class="hl-grid">
        <article v-for="item in items" :key="item.id" class="hl-card">
          <div class="hl-card-head">
            <span class="hl-badge" :class="`hl-${typeClass(item.type)}`">{{ item.type }}</span>
            <router-link class="hl-card-source" :to="sourceLink(item)">
              {{ item.document_title || '查看原文' }} →
            </router-link>
          </div>
          <div class="hl-card-text" v-html="cleanHighlight(item.content)"></div>
          <div v-if="loggedIn" class="hl-card-actions">
            <button
              type="button"
              class="hl-mark-btn known"
              :class="{ active: marks[item.id] === 'known' }"
              :disabled="markingId === item.id"
              @click="markItem(item, 'known')"
            >
              已掌握
            </button>
            <button
              type="button"
              class="hl-mark-btn unclear"
              :class="{ active: marks[item.id] === 'unclear' }"
              :disabled="markingId === item.id"
              @click="markItem(item, 'unclear')"
            >
              不熟
            </button>
          </div>
        </article>
      </div>

      <el-empty v-if="!loading && !items.length" description="暂无速记点" />

      <div v-if="items.length < total" class="load-more">
        <el-button :loading="loading" @click="load(false)">
          加载更多（{{ items.length }} / {{ total }}）
        </el-button>
      </div>
    </template>
  </div>
</template>
