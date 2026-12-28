<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchStudyLeaderboard } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { StudyLeaderboardOut } from '@/types'

type Period = 'today' | 'week' | 'month' | 'all'

const PERIODS: Array<{ key: Period; label: string; desc: string }> = [
  { key: 'today', label: '今日榜', desc: '今天的学习时长排行' },
  { key: 'week', label: '本周榜', desc: '本周（周一起）的学习时长排行' },
  { key: 'month', label: '本月榜', desc: '本月（1 号起）的学习时长排行' },
  { key: 'all', label: '总榜', desc: '历史累计学习时长排行' },
]

const period = ref<Period>('today')
const loading = ref(true)
const data = ref<StudyLeaderboardOut | null>(null)

const currentPeriodDesc = computed(
  () => PERIODS.find((item) => item.key === period.value)?.desc || '',
)

function formatDuration(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const restMinutes = minutes % 60
  return restMinutes ? `${hours} 小时 ${restMinutes} 分钟` : `${hours} 小时`
}

function avatarText(username: string) {
  return (username || '?').slice(0, 1).toUpperCase()
}

async function load() {
  loading.value = true
  try {
    data.value = await fetchStudyLeaderboard({ period: period.value, limit: 50 })
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载学习排行榜失败'))
  } finally {
    loading.value = false
  }
}

watch(period, () => {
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
        <p>{{ currentPeriodDesc }} · 仅统计有效学习时长（切到后台或长时间无操作自动暂停）</p>
      </div>
      <div class="leaderboard-participants">
        <span class="lb-participant-num">{{ data?.participant_count ?? 0 }}</span>
        <span class="lb-participant-label">人参与本周期学习</span>
      </div>
    </section>

    <div class="leaderboard-tabs">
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
            <div class="my-study-title">我的学习时长</div>
            <div class="my-study-duration">{{ formatDuration(data.my_seconds) }}</div>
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
            <div class="num">{{ data.my_document_count }}</div>
            <div class="label">已学文档</div>
          </div>
          <div class="my-study-stat">
            <div class="num">{{ data.my_note_count }}</div>
            <div class="label">笔记数</div>
          </div>
        </div>
      </section>

      <section class="lb-panel">
        <div class="lb-panel-head">
          <h2>{{ PERIODS.find((item) => item.key === period)?.label || '学习排行榜' }}</h2>
          <span>{{ data.items.length }} 人上榜</span>
        </div>

        <div v-if="data.items.length" class="lb-table">
          <div class="lb-row lb-head-row">
            <span>排名</span>
            <span>用户名</span>
            <span class="lb-col-extra num">学习天数</span>
            <span class="lb-col-extra num">已学文档</span>
            <span class="lb-col-extra num">笔记数</span>
            <span class="num">学习时长</span>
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
            <span class="lb-col-extra num">{{ item.study_days }} 天</span>
            <span class="lb-col-extra num">{{ item.document_count }} 篇</span>
            <span class="lb-col-extra num">{{ item.note_count }} 条</span>
            <span class="lb-duration num">{{ formatDuration(item.seconds) }}</span>
          </div>
        </div>

        <el-empty v-else description="本周期还没有学习记录，去读一篇内容吧">
          <router-link to="/">
            <el-button type="primary">去学习</el-button>
          </router-link>
        </el-empty>
      </section>
    </template>
  </div>
</template>
