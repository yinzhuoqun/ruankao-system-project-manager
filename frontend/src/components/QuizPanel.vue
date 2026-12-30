<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchQuizSection, submitQuizAnswer } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { QuizQuestion } from '@/types'

const props = withDefaults(
  defineProps<{
    sectionId?: number
    questions?: QuizQuestion[]
    mode?: 'section' | 'wrongbook'
  }>(),
  { mode: 'section' },
)

const emit = defineEmits<{
  (e: 'answered', question: QuizQuestion, correct: boolean): void
  (e: 'resolved', question: QuizQuestion): void
  (e: 'remove', question: QuizQuestion): void
}>()

const items = ref<QuizQuestion[]>([])
const loading = ref(false)
const loadError = ref('')
const submittingUid = ref<string | null>(null)

async function loadQuestions() {
  if (props.questions) {
    items.value = props.questions.map((q) => ({ ...q }))
    return
  }
  if (!props.sectionId) return
  loading.value = true
  loadError.value = ''
  try {
    const data = await fetchQuizSection(props.sectionId)
    items.value = data.questions
  } catch (error) {
    loadError.value = apiErrorMessage(error, '加载练习失败')
  } finally {
    loading.value = false
  }
}

onMounted(loadQuestions)

// 错题本模式下父组件移除已掌握题目时同步裁剪本地列表，保留其余题目的作答状态
watch(
  () => props.questions,
  (next) => {
    if (!next) return
    const allowed = new Set(next.map((q) => q.uid))
    items.value = items.value.filter((q) => allowed.has(q.uid))
  },
)

const answeredCount = computed(() => items.value.filter((q) => q.my_answer != null).length)
const correctCount = computed(() => items.value.filter((q) => q.my_correct === true).length)
const allDone = computed(
  () => items.value.length > 0 && answeredCount.value === items.value.length,
)

function optionClass(q: QuizQuestion, key: string) {
  if (q.my_answer == null) return ''
  if (key === q.answer) return 'is-correct'
  if (key === q.my_answer) return 'is-wrong'
  return 'is-dim'
}

async function choose(q: QuizQuestion, key: string) {
  if (q.my_answer != null || submittingUid.value === q.uid || q.section_id == null) return
  submittingUid.value = q.uid
  try {
    const res = await submitQuizAnswer({
      section_id: q.section_id,
      number: q.number,
      selected: key,
    })
    q.my_answer = res.my_answer
    q.my_correct = res.my_correct
    q.answer = res.answer
    if (res.analysis && !q.analysis) q.analysis = res.analysis
    emit('answered', q, res.correct)
    if (res.correct && props.mode === 'wrongbook') {
      // 留出短暂时间展示答对反馈，再从错题本移除
      window.setTimeout(() => emit('resolved', q), 1200)
    }
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '提交答案失败'))
  } finally {
    submittingUid.value = null
  }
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
</script>

<template>
  <div class="quiz-panel">
    <div v-if="loading" class="quiz-loading">正在加载题目…</div>
    <div v-else-if="loadError" class="quiz-error">
      <span>{{ loadError }}</span>
      <button type="button" class="quiz-retry" @click="loadQuestions">重试</button>
    </div>
    <template v-else>
      <div v-if="mode === 'section' && items.length" class="quiz-summary">
        <span>共 {{ items.length }} 题</span>
        <span>已答 {{ answeredCount }} 题</span>
        <span v-if="allDone" class="quiz-summary-done">
          全部完成，正确率 {{ Math.round((correctCount / items.length) * 100) }}%
        </span>
        <span v-else>答对 {{ correctCount }} 题</span>
      </div>

      <div
        v-for="(q, index) in items"
        :key="q.uid"
        class="quiz-question"
        :class="{ 'is-correct': q.my_correct === true, 'is-wrong': q.my_correct === false }"
      >
        <div class="quiz-question-head">
          <span class="quiz-number">{{ index + 1 }}</span>
          <div class="quiz-stem" v-html="renderText(q.stem)"></div>
          <button
            v-if="mode === 'wrongbook'"
            type="button"
            class="quiz-remove-btn"
            title="已掌握，移出错题本"
            @click="emit('remove', q)"
          >
            移出
          </button>
        </div>
        <ul class="quiz-options">
          <li v-for="opt in q.options" :key="opt.key">
            <button
              type="button"
              class="quiz-option"
              :class="optionClass(q, opt.key)"
              :disabled="q.my_answer != null || submittingUid === q.uid"
              @click="choose(q, opt.key)"
            >
              <span class="quiz-option-key">{{ opt.key }}</span>
              <span class="quiz-option-text" v-html="renderText(opt.text)"></span>
              <el-icon
                v-if="q.my_answer != null && opt.key === q.answer"
                class="quiz-option-mark is-correct"
              >
                <Check />
              </el-icon>
              <el-icon
                v-else-if="q.my_answer === opt.key && q.my_correct === false"
                class="quiz-option-mark is-wrong"
              >
                <Close />
              </el-icon>
            </button>
          </li>
        </ul>
        <div
          v-if="q.my_answer != null"
          class="quiz-feedback"
          :class="{ wrong: q.my_correct === false }"
        >
          <div class="quiz-feedback-title">
            <template v-if="q.my_correct === true">回答正确</template>
            <template v-else>回答错误，正确答案是 {{ q.answer }}</template>
          </div>
          <div v-if="q.analysis" class="quiz-analysis">
            <span class="quiz-analysis-label">解析</span>
            <div class="quiz-analysis-text" v-html="renderText(q.analysis)"></div>
          </div>
        </div>
      </div>
    </template>
  </div>
</template>
