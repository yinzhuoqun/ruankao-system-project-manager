<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchStudyLeaderboard } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { StudyLeaderboardItem, StudyLeaderboardOut } from '@/types'

type Period = 'today' | 'week' | 'month' | 'all'
type Metric = 'time' | 'streak' | 'documents' | 'quiz'
type ColumnKey =
  | 'seconds'
  | 'study_days'
  | 'document_count'
  | 'note_count'
  | 'streak_days'
  | 'completed_document_count'
  | 'quiz_answered'
  | 'quiz_correct'
  | 'quiz_accuracy'

const PERIODS: Array<{ key: Period; label: string; desc: string }> = [
  { key: 'today', label: '今日榜', desc: '今天的学习时长排行' },
  { key: 'week', label: '本周榜', desc: '本周（周一起）的学习时长排行' },
  { key: 'month', label: '本月榜', desc: '本月（1 号起）的学习时长排行' },
  { key: 'all', label: '总榜', desc: '历史累计学习时长排行' },
]

const METRICS: Array<{ key: Metric; label: string; desc: string }> = [
  { key: 'time', label: '学习时长', desc: '按有效学习时长排行' },
  { key: 'streak', label: '连续打卡', desc: '按连续学习天数排行（累计）' },
  { key: 'documents', label: '学完文档', desc: '按已学完（进度≥95%）的文档数排行（累计）' },
  { key: 'quiz', label: '刷题正确率', desc: '按练习正确率排行，至少答过 10 题（累计）' },
]

// 每个维度固定 3 个次要列 + 1 个主列，与表格 6 列布局对应
const COLUMNS: Record<Metric, Array<{ key: ColumnKey; label: string }>> = {
  time: [
    { key: 'study_days', label: '学习天数' },
    { key: 'document_count', label: '已学文档' },
    { key: 'note_count', label: '笔记数' },
    { key: 'seconds', label: '学习时长' },
  ],
  streak: [
    { key: 'study_days', label: '学习天数' },
    { key: 'completed_document_count', label: '已学完' },
    { key: 'seconds', label: '学习时长' },
    { key: 'streak_days', label: '连续天数' },
  ],
  documents: [
    { key: 'study_days', label: '学习天数' },
    { key: 'note_count', label: '笔记数' },
    { key: 'seconds', label: '学习时长' },
    { key: 'completed_document_count', label: '已学完' },
  ],
  quiz: [
    { key: 'quiz_answered', label: '已答题数' },
    { key: 'quiz_correct', label: '答对题数' },
    { key: 'seconds', label: '学习时长' },
    { key: 'quiz_accuracy', label: '正确率' },
  ],
}

const metric = ref<Metric>('time')
const period = ref<Period>('today')
const loading = ref(true)
const data = ref<StudyLeaderboardOut | null>(null)

const currentMetric = computed(() => METRICS.find((item) => item.key === metric.value))
const currentPeriod = computed(() => PERIODS.find((item) => item.key === period.value))
const columns = computed(() => COLUMNS[metric.value])
const extraColumns = computed(() => columns.value.slice(0, 3))
const mainColumn = computed(() => columns.value[3])

const headDesc = computed(() => {
  if (metric.value === 'time') {
    return `${currentPeriod.value?.desc || ''} · 仅统计有效学习时长（切到后台或长时间无操作自动暂停）`
  }
  return currentMetric.value?.desc || ''
})

const myMainValue = computed(() => {
  if (!data.value) return '—'
  if (metric.value === 'streak') return `${data.value.my_streak_days} 天`
  if (metric.value === 'documents') return `${data.value.my_completed_document_count} 篇`
  if (metric.value === 'quiz') {
    const accuracy = Math.round((data.value.my_quiz_accuracy || 0) * 100)
    return `${accuracy}%（已答 ${data.value.my_quiz_answered} 题）`
  }
  return formatDuration(data.value.my_seconds)
})

const myMainLabel = computed(() => {
  if (metric.value === 'streak') return '我的连续打卡'
  if (metric.value === 'documents') return '我的已学完文档'
  if (metric.value === 'quiz') return '我的刷题正确率'
  return '我的学习时长'
})

function formatDuration(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const restMinutes = minutes % 60
  return restMinutes ? `${hours} 小时 ${restMinutes} 分钟` : `${hours} 小时`
}

function formatValue(item: StudyLeaderboardItem, key: ColumnKey) {
  if (key === 'seconds') return formatDuration(item.seconds)
  if (key === 'study_days') return `${item.study_days} 天`
  if (key === 'document_count') return `${item.document_count} 篇`
  if (key === 'note_count') return `${item.note_count} 条`
  if (key === 'streak_days') return `${item.streak_days} 天`
  if (key === 'completed_document_count') return `${item.completed_document_count} 篇`
  if (key === 'quiz_answered') return `${item.quiz_answered} 题`
  if (key === 'quiz_correct') return `${item.quiz_correct} 题`
  if (key === 'quiz_accuracy') return `${Math.round((item.quiz_accuracy || 0) * 100)}%`
  return ''
}

function avatarText(username: string) {
  return (username || '?').slice(0, 1).toUpperCase()
}

async function load() {
  loading.value = true
  try {
    data.value = await fetchStudyLeaderboard({
      period: metric.value === 'time' ? period.value : 'all',
      metric: metric.value,
      limit: 50,
    })
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载学习排行榜失败'))
  } finally {
    loading.value = false
  }
}

watch([period, metric], () => {
  void load()
})

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="leaderboard-page">
    <section class="leaderboard-head">
      <div>
        <h1>学习排行榜</h1>
        <p>{{ headDesc }}</p>
      </div>
      <div class="leaderboard-participants">
        <span class="lb-participant-num">{{ data?.participant_count ?? 0 }}</span>
        <span class="lb-participant-label">人参与本榜单</span>
      </div>
    </section>

    <div class="leaderboard-tabs leaderboard-metric-tabs">
      <button
        v-for="item in METRICS"
        :key="item.key"
        class="leaderboard-tab"
        :class="{ active: metric === item.key }"
        type="button"
        @click="metric = item.key"
      >
        {{ item.label }}
      </button>
    </div>

    <div v-if="metric === 'time'" class="leaderboard-tabs">
      <button
        v-for="item in PERIODS"
        :key="item.key"
        class="leaderboard-tab"
        :class="{ active: period === item.key }"
        type="button"
        @click="period = item.key"
      >
        {{ item.label }}
      </button>
    </div>

    <div v-if="loading && !data" class="page-loading">
      <el-skeleton :rows="8" animated />
    </div>

    <template v-else-if="data">
      <section class="my-study-card">
        <div class="my-study-main">
          <div class="my-study-rank">
            <div class="my-study-rank-num">{{ data.my_rank ?? '—' }}</div>
            <div class="my-study-rank-label">我的排名</div>
          </div>
          <div>
            <div class="my-study-title">{{ myMainLabel }}</div>
            <div class="my-study-duration">{{ myMainValue }}</div>
            <div v-if="data.my_goal" class="my-study-goal">我的目标：{{ data.my_goal }}</div>
          </div>
        </div>
        <div class="my-study-stats">
          <div class="my-study-stat">
            <div class="num">{{ data.my_streak_days }}</div>
            <div class="label">连续学习天数</div>
          </div>
          <div class="my-study-stat">
            <div class="num">{{ data.my_study_days }}</div>
            <div class="label">学习天数</div>
          </div>
          <div class="my-study-stat">
            <div class="num">{{ data.my_completed_document_count }}</div>
            <div class="label">已学完文档</div>
          </div>
          <div class="my-study-stat">
            <div class="num">{{ Math.round((data.my_quiz_accuracy || 0) * 100) }}%</div>
            <div class="label">刷题正确率</div>
          </div>
        </div>
      </section>

      <section class="lb-panel">
        <div class="lb-panel-head">
          <h2>{{ currentMetric?.label }}{{ metric === 'time' ? currentPeriod?.label : '榜' }}</h2>
          <span>{{ data.items.length }} 人上榜</span>
        </div>

        <div v-if="data.items.length" class="lb-table">
          <div class="lb-row lb-head-row">
            <span>排名</span>
            <span>用户名</span>
            <span v-for="col in extraColumns" :key="col.key" class="lb-col-extra num">
              {{ col.label }}
            </span>
            <span class="num">{{ mainColumn.label }}</span>
          </div>
          <div
            v-for="item in data.items"
            :key="item.user_id"
            class="lb-row"
            :class="{ 'is-me': item.is_me }"
          >
            <span class="lb-rank" :class="`lb-rank-${item.rank}`">{{ item.rank }}</span>
            <span class="lb-user">
              <span class="lb-avatar">{{ avatarText(item.username) }}</span>
              <span class="lb-user-text">
                <span class="lb-name-line">
                  <span class="lb-username">{{ item.username }}</span>
                  <span v-if="item.is_me" class="lb-me-tag">我</span>
                </span>
                <span v-if="item.goal" class="lb-goal">「{{ item.goal }}」</span>
              </span>
            </span>
            <span v-for="col in extraColumns" :key="col.key" class="lb-col-extra num">
              {{ formatValue(item, col.key) }}
            </span>
            <span class="lb-duration num">{{ formatValue(item, mainColumn.key) }}</span>
          </div>
        </div>

        <el-empty
          v-else
          :description="
            metric === 'time'
              ? '本周期还没有学习记录，去读一篇内容吧'
              : '还没有人满足该维度的上榜条件'
          "
        >
          <router-link to="/">
            <el-button type="primary">去学习</el-button>
          </router-link>
        </el-empty>
      </section>
    </template>
  </div>
</template>
