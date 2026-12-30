<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchCaseChecks, fetchCases, setCaseCheck } from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import type { CaseItem, CasePoint } from '@/types'

const cases = ref<CaseItem[]>([])
const checks = ref<Record<string, number[]>>({})
const expanded = ref<Record<string, boolean>>({})
const revealed = ref<Record<string, boolean>>({})
const pending = ref('')
const filter = ref<'all' | 'todo'>('all')
const loading = ref(true)

const totalPoints = computed(() =>
  cases.value.reduce((sum, item) => sum + item.points.length, 0),
)
const checkedTotal = computed(() =>
  cases.value.reduce((sum, item) => sum + checkedOf(item), 0),
)
const todoCount = computed(
  () => cases.value.filter((item) => checkedOf(item) < item.points.length).length,
)
const filteredCases = computed(() =>
  filter.value === 'todo'
    ? cases.value.filter((item) => checkedOf(item) < item.points.length)
    : cases.value,
)

function keyOf(uid: string, index: number) {
  return `${uid}-${index}`
}

function hasCheck(item: CaseItem, index: number) {
  return (checks.value[item.uid] || []).includes(index)
}

function checkedOf(item: CaseItem) {
  return (checks.value[item.uid] || []).length
}

function percentOf(item: CaseItem) {
  return item.points.length ? Math.round((checkedOf(item) / item.points.length) * 100) : 0
}

function toggleExpanded(uid: string) {
  expanded.value = { ...expanded.value, [uid]: !expanded.value[uid] }
}

function toggleRevealed(uid: string) {
  revealed.value = { ...revealed.value, [uid]: !revealed.value[uid] }
}

function groupedPoints(item: CaseItem) {
  const groups: Array<{ number: number; points: CasePoint[] }> = []
  for (const point of item.points) {
    let group = groups.find((entry) => entry.number === point.question_number)
    if (!group) {
      group = { number: point.question_number, points: [] }
      groups.push(group)
    }
    group.points.push(point)
  }
  return groups
}

async function toggleCheck(item: CaseItem, index: number) {
  const key = keyOf(item.uid, index)
  if (pending.value === key) return
  pending.value = key
  const checked = hasCheck(item, index)
  try {
    await setCaseCheck(item.uid, index, !checked)
    const list = checks.value[item.uid] || []
    checks.value = {
      ...checks.value,
      [item.uid]: checked ? list.filter((value) => value !== index) : [...list, index],
    }
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存自评结果失败'))
  } finally {
    pending.value = ''
  }
}

async function load() {
  loading.value = true
  try {
    const [caseList, checkList] = await Promise.all([fetchCases(), fetchCaseChecks()])
    cases.value = caseList
    const map: Record<string, number[]> = {}
    for (const check of checkList) {
      if (!map[check.case_uid]) map[check.case_uid] = []
      map[check.case_uid].push(check.point_index)
    }
    checks.value = map
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载案例自评失败'))
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div class="cases-page">
    <section class="cases-head">
      <div>
        <h1>案例自评</h1>
        <p>先自己作答，再对照参考要点逐条勾选，检验答题覆盖度；勾选结果按账号保存</p>
      </div>
      <div class="cases-overall">
        <div class="cases-overall-num">
          {{ checkedTotal }}<span>/{{ totalPoints }}</span>
        </div>
        <div class="cases-overall-label">已覆盖要点</div>
      </div>
    </section>

    <div class="cases-toolbar">
      <div class="type-pills">
        <button
          type="button"
          class="type-pill"
          :class="{ active: filter === 'all' }"
          @click="filter = 'all'"
        >
          全部案例（{{ cases.length }}）
        </button>
        <button
          type="button"
          class="type-pill"
          :class="{ active: filter === 'todo' }"
          @click="filter = 'todo'"
        >
          未完成（{{ todoCount }}）
        </button>
      </div>
    </div>

    <div v-if="loading" class="page-loading">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="!cases.length" class="cases-empty">
      <div class="cases-empty-title">暂无可自评的案例</div>
      <p>学习内容里包含「案例分析」与参考答案要点的小节会自动出现在这里。</p>
    </div>

    <div v-else-if="!filteredCases.length" class="cases-empty">
      <div class="cases-empty-title">所有案例都已完成</div>
      <p>切换到「全部案例」可以回顾已完成的题目。</p>
    </div>

    <div v-else class="cases-list">
      <article v-for="item in filteredCases" :key="item.uid" class="case-card">
        <div class="case-card-top">
          <div class="case-tags">
            <span v-if="item.day" class="case-tag day">Day {{ item.day }}</span>
            <span v-if="item.chapter_code" class="case-tag">
              {{ item.chapter_code }} {{ item.chapter_title }}
            </span>
          </div>
          <router-link
            class="case-source"
            :to="`/documents/${item.document_id}#sec-${item.section_id}`"
          >
            查看原文 →
          </router-link>
        </div>

        <h3 class="case-title">{{ item.title }}</h3>

        <div v-if="item.background" class="case-background" :class="{ collapsed: !expanded[item.uid] }">
          <MarkdownView :source="item.background" />
        </div>
        <button
          v-if="item.background.length > 180"
          type="button"
          class="case-toggle"
          @click="toggleExpanded(item.uid)"
        >
          {{ expanded[item.uid] ? '收起背景' : '展开背景' }}
        </button>

        <div v-if="item.questions.length" class="case-questions">
          <div v-for="question in item.questions" :key="question.number" class="case-question">
            <span class="case-q-num">问 {{ question.number }}</span>
            <span class="case-q-text">{{ question.text }}</span>
          </div>
        </div>

        <div class="case-points-head">
          <span class="case-points-title">
            参考要点 · 已覆盖 {{ checkedOf(item) }}/{{ item.points.length }}
          </span>
          <button type="button" class="case-toggle" @click="toggleRevealed(item.uid)">
            {{ revealed[item.uid] ? '隐藏要点' : '对照参考要点' }}
          </button>
        </div>
        <div class="case-progress">
          <div class="progress-track">
            <div class="progress-fill" :style="{ width: `${percentOf(item)}%` }"></div>
          </div>
          <span class="case-progress-text">{{ percentOf(item) }}%</span>
        </div>

        <div v-if="revealed[item.uid]" class="case-points">
          <template v-for="group in groupedPoints(item)" :key="group.number">
            <div class="case-points-sub">问 {{ group.number }} 要点</div>
            <button
              v-for="point in group.points"
              :key="point.index"
              type="button"
              class="case-point"
              :class="{ checked: hasCheck(item, point.index) }"
              :disabled="pending === keyOf(item.uid, point.index)"
              @click="toggleCheck(item, point.index)"
            >
              <span class="case-point-check">
                <el-icon><Check /></el-icon>
              </span>
              <span class="case-point-text">{{ point.text }}</span>
            </button>
          </template>
        </div>
      </article>
    </div>
  </div>
</template>
