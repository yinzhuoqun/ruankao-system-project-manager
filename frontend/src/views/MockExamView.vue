<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  fetchChapters,
  fetchMockStats,
  generateMockQuestions,
  startMockExam,
  submitMockExam,
} from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { ChapterCard, MockQuestion, MockResultQuestion, MockStatsOut, MockSubmitOut } from '@/types'

const COUNT_OPTIONS = [20, 30, 50, 75]
const SECONDS_PER_QUESTION = 90

const phase = ref<'setup' | 'exam' | 'result'>('setup')
const chapters = ref<ChapterCard[]>([])
const chapterCode = ref('')
const count = ref(30)
const starting = ref(false)
const generating = ref(false)
const stats = ref<MockStatsOut | null>(null)
const submitting = ref(false)
const questions = ref<MockQuestion[]>([])
const answers = ref<Record<string, string>>({})
const currentIndex = ref(0)
const duration = ref(0)
const remaining = ref(0)
const elapsed = ref(0)
const result = ref<MockSubmitOut | null>(null)
let timer: number | undefined

const chapterOptions = computed(() =>
  chapters.value.map((item) => ({ label: `${item.code} ${item.title}`, value: item.code })),
)
const currentQuestion = computed(() => questions.value[currentIndex.value] || null)
const answeredCount = computed(
  () => questions.value.filter((question) => Boolean(answers.value[question.uid])).length,
)
const estimatedMinutes = computed(() =>
  Math.round((count.value * SECONDS_PER_QUESTION) / 60),
)

function formatClock(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = total % 60
  const pad = (value: number) => String(value).padStart(2, '0')
  return hours > 0
    ? `${pad(hours)}:${pad(minutes)}:${pad(secs)}`
    : `${pad(minutes)}:${pad(secs)}`
}

function formatDuration(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const rest = minutes % 60
  return rest ? `${hours} 小时 ${rest} 分钟` : `${hours} 小时`
}

function escapeHtml(text: string) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function renderText(text: string) {
  if (!text) return ''
  return escapeHtml(text)
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    .replace(/`([^`]+)`/g, '<code>$1</code>')
    .replace(/\n/g, '<br />')
}

function answerOf(question: MockQuestion) {
  return answers.value[question.uid] || ''
}

function pick(question: MockQuestion, key: string) {
  if (phase.value !== 'exam') return
  answers.value = { ...answers.value, [question.uid]: key }
}

function goTo(index: number) {
  currentIndex.value = Math.max(0, Math.min(index, questions.value.length - 1))
}

function resultOptionClass(item: MockResultQuestion, key: string) {
  if (key === item.answer) return 'is-correct'
  if (key === item.selected) return 'is-wrong'
  return 'is-dim'
}

function startTimer() {
  stopTimer()
  timer = window.setInterval(() => {
    remaining.value = Math.max(0, remaining.value - 1)
    elapsed.value += 1
    if (remaining.value <= 0) {
      stopTimer()
      void submit(true)
    }
  }, 1000)
}

function stopTimer() {
  if (timer !== undefined) {
    window.clearInterval(timer)
    timer = undefined
  }
}

function onBeforeUnload(event: BeforeUnloadEvent) {
  event.preventDefault()
  event.returnValue = ''
}

async function loadStats() {
  try {
    stats.value = await fetchMockStats(chapterCode.value || undefined)
  } catch {
    stats.value = null
  }
}

async function expandBank() {
  if (generating.value) return
  generating.value = true
  try {
    const res = await generateMockQuestions({ chapter_code: chapterCode.value || undefined })
    await loadStats()
    if (res.created > 0) {
      ElMessage.success(
        `已新增 ${res.created} 道题${res.skipped ? `，过滤 ${res.skipped} 道` : ''}，下次组卷即可抽到`,
      )
    } else {
      ElMessage.warning('本次没有生成有效题目，请稍后再试')
    }
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, 'AI 扩充题库失败'))
  } finally {
    generating.value = false
  }
}

async function start() {
  if (starting.value) return
  starting.value = true
  try {
    const data = await startMockExam({
      count: count.value,
      chapter_code: chapterCode.value || undefined,
    })
    if (!data.questions.length) {
      ElMessage.warning('题库暂无可抽取的题目')
      return
    }
    questions.value = data.questions
    answers.value = {}
    currentIndex.value = 0
    duration.value = data.duration_seconds
    remaining.value = data.duration_seconds
    elapsed.value = 0
    result.value = null
    phase.value = 'exam'
    if (data.questions.length < count.value) {
      ElMessage.info(`题库题目不足，本次共抽取 ${data.questions.length} 题`)
    }
    startTimer()
    window.addEventListener('beforeunload', onBeforeUnload)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '开始模考失败'))
  } finally {
    starting.value = false
  }
}

async function submit(auto = false) {
  if (phase.value !== 'exam' || submitting.value) return
  const unanswered = questions.value.length - answeredCount.value
  if (!auto && unanswered > 0) {
    try {
      await ElMessageBox.confirm(
        `还有 ${unanswered} 道题未作答，确定交卷吗？`,
        '交卷确认',
        { confirmButtonText: '交卷', cancelButtonText: '继续答题', type: 'warning' },
      )
    } catch {
      return
    }
  }
  submitting.value = true
  stopTimer()
  try {
    result.value = await submitMockExam({
      answers: questions.value.map((question) => ({
        uid: question.uid,
        selected: answers.value[question.uid] || null,
      })),
      duration_seconds: elapsed.value,
    })
    phase.value = 'result'
    window.removeEventListener('beforeunload', onBeforeUnload)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '交卷失败，请重试'))
    if (remaining.value > 0) startTimer()
  } finally {
    submitting.value = false
  }
}

function backToSetup() {
  stopTimer()
  window.removeEventListener('beforeunload', onBeforeUnload)
  phase.value = 'setup'
  questions.value = []
  answers.value = {}
  result.value = null
}

onMounted(async () => {
  void loadStats()
  try {
    const res = await fetchChapters()
    chapters.value = res.parts.flatMap((part) => part.chapters)
  } catch {
    // 忽略章节加载失败
  }
})

watch(chapterCode, () => {
  void loadStats()
})

onBeforeUnmount(() => {
  stopTimer()
  window.removeEventListener('beforeunload', onBeforeUnload)
})
</script>

<template>
  <div class="mock-page">
    <section v-if="phase === 'setup'" class="mock-setup">
      <h1>模拟考试</h1>
      <p>从每日学习内容的练习题库随机组卷，交卷后统一判分，错题自动进入错题本。</p>
      <div class="mock-setup-grid">
        <div class="mock-field">
          <span class="mock-field-label">考试范围</span>
          <el-select v-model="chapterCode" clearable placeholder="全部章节" class="chapter-select">
            <el-option
              v-for="opt in chapterOptions"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </div>
        <div class="mock-field">
          <span class="mock-field-label">题量</span>
          <div class="type-pills">
            <button
              v-for="size in COUNT_OPTIONS"
              :key="size"
              type="button"
              class="type-pill"
              :class="{ active: count === size }"
              @click="count = size"
            >
              {{ size }} 题
            </button>
          </div>
        </div>
      </div>
      <div class="mock-setup-tip">
        每题建议 90 秒，本次预计 {{ estimatedMinutes }} 分钟；答题过程中请勿刷新页面。
        <template v-if="stats">
          当前范围题库：教材 {{ stats.digest }} 题 · AI {{ stats.ai }} 题，AI 题按约 30% 比例抽入试卷。
        </template>
      </div>
      <div class="mock-setup-actions">
        <el-button type="primary" size="large" :loading="starting" @click="start">
          开始模考
        </el-button>
        <el-button size="large" :loading="generating" @click="expandBank">
          AI 扩充题库
        </el-button>
      </div>
    </section>

    <template v-else-if="phase === 'exam' && currentQuestion">
      <section class="mock-exam-head">
        <div class="mock-timer" :class="{ urgent: remaining <= 300 }">
          <span class="mock-timer-label">剩余时间</span>
          <strong>{{ formatClock(remaining) }}</strong>
        </div>
        <div class="mock-progress">已答 {{ answeredCount }} / {{ questions.length }}</div>
        <el-button type="primary" :loading="submitting" @click="submit(false)">交卷</el-button>
      </section>

      <section class="mock-body">
        <div class="mock-main">
          <div class="quiz-question mock-question">
            <div class="quiz-question-head">
              <span class="quiz-number">{{ currentIndex + 1 }}</span>
              <div class="quiz-stem" v-html="renderText(currentQuestion.stem)"></div>
              <span v-if="currentQuestion.source === 'ai'" class="mock-ai-badge">AI 生成</span>
            </div>
            <ul class="quiz-options">
              <li v-for="opt in currentQuestion.options" :key="opt.key">
                <button
                  type="button"
                  class="quiz-option"
                  :class="{ 'is-correct': answerOf(currentQuestion) === opt.key }"
                  @click="pick(currentQuestion, opt.key)"
                >
                  <span class="quiz-option-key">{{ opt.key }}</span>
                  <span class="quiz-option-text" v-html="renderText(opt.text)"></span>
                </button>
              </li>
            </ul>
            <div class="mock-source">
              {{ currentQuestion.chapter_code }} {{ currentQuestion.chapter_title }} ·
              {{ currentQuestion.document_title }}
            </div>
          </div>
          <div class="mock-actions">
            <el-button :disabled="currentIndex === 0" @click="goTo(currentIndex - 1)">
              上一题
            </el-button>
            <el-button
              :disabled="currentIndex >= questions.length - 1"
              @click="goTo(currentIndex + 1)"
            >
              下一题
            </el-button>
          </div>
        </div>

        <aside class="mock-sheet">
          <div class="mock-sheet-title">答题卡</div>
          <div class="mock-sheet-grid">
            <button
              v-for="(question, index) in questions"
              :key="question.uid"
              type="button"
              class="mock-sheet-item"
              :class="{
                answered: Boolean(answers[question.uid]),
                current: index === currentIndex,
              }"
              @click="goTo(index)"
            >
              {{ index + 1 }}
            </button>
          </div>
          <div class="mock-sheet-tip">未作答 {{ questions.length - answeredCount }} 题</div>
        </aside>
      </section>
    </template>

    <template v-else-if="phase === 'result' && result">
      <section class="mock-result-head">
        <div class="mock-result-title">
          <h1>模考结果</h1>
          <p>
            {{ result.total }} 题 · 正确 {{ result.correct_count }} 题 · 用时
            {{ formatDuration(result.duration_seconds) }}
          </p>
        </div>
        <div class="mock-score" :class="{ pass: result.score >= 60 }">
          <strong>{{ result.score }}</strong>
          <span>分</span>
        </div>
      </section>

      <div class="mock-result-note">
        及格线 60 分（正确率 60%）；本次答错的题已自动进入错题本。
      </div>

      <div class="mock-result-actions">
        <el-button type="primary" @click="backToSetup">再考一次</el-button>
        <router-link to="/wrong-book">
          <el-button>查看错题本</el-button>
        </router-link>
      </div>

      <div class="mock-result-list">
        <div
          v-for="(item, index) in result.questions"
          :key="item.uid"
          class="quiz-question mock-result-item"
          :class="{ 'is-correct': item.correct, 'is-wrong': !item.correct }"
        >
          <div class="quiz-question-head">
            <span class="quiz-number">{{ index + 1 }}</span>
            <div class="quiz-stem" v-html="renderText(item.stem)"></div>
            <span v-if="item.source === 'ai'" class="mock-ai-badge">AI 生成</span>
          </div>
          <ul class="quiz-options">
            <li v-for="opt in item.options" :key="opt.key">
              <button
                type="button"
                class="quiz-option"
                :class="resultOptionClass(item, opt.key)"
                disabled
              >
                <span class="quiz-option-key">{{ opt.key }}</span>
                <span class="quiz-option-text" v-html="renderText(opt.text)"></span>
              </button>
            </li>
          </ul>
          <div class="quiz-feedback" :class="{ wrong: !item.correct }">
            <div class="quiz-feedback-title">
              <template v-if="item.correct">回答正确</template>
              <template v-else-if="!item.selected">未作答，正确答案是 {{ item.answer }}</template>
              <template v-else>回答错误，正确答案是 {{ item.answer }}</template>
            </div>
            <div v-if="item.analysis" class="quiz-analysis">
              <span class="quiz-analysis-label">解析</span>
              <div class="quiz-analysis-text" v-html="renderText(item.analysis)"></div>
            </div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
