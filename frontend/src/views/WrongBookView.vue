<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage } from 'element-plus'

import { fetchWrongBook, removeWrongQuestion } from '@/api'
import { apiErrorMessage } from '@/api/http'
import QuizPanel from '@/components/QuizPanel.vue'
import type { QuizQuestion, WrongBookOut, WrongQuestionGroup } from '@/types'

const loading = ref(true)
const loadError = ref('')
const data = ref<WrongBookOut | null>(null)

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    data.value = await fetchWrongBook()
  } catch (error) {
    loadError.value = apiErrorMessage(error, '加载错题本失败')
  } finally {
    loading.value = false
  }
}

function removeLocal(group: WrongQuestionGroup, question: QuizQuestion) {
  group.questions = group.questions.filter((item) => item.uid !== question.uid)
  if (data.value) {
    data.value.groups = data.value.groups.filter((item) => item.questions.length > 0)
    data.value.total = data.value.groups.reduce((sum, item) => sum + item.questions.length, 0)
  }
}

async function removeFromBook(group: WrongQuestionGroup, question: QuizQuestion) {
  try {
    await removeWrongQuestion(question.uid)
    removeLocal(group, question)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '移出错题本失败'))
  }
}

onMounted(load)
</script>

<template>
  <div class="wrongbook-page">
    <section class="wrongbook-head">
      <h1>错题本</h1>
      <p>练习中答错的题会自动收录；在这里重做答对或点击「移出」，即视为已掌握。</p>
    </section>

    <div v-if="loading" class="page-loading">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="loadError" class="wrongbook-error">
      <span>{{ loadError }}</span>
      <el-button @click="load">重试</el-button>
    </div>

    <div v-else-if="!data || !data.total" class="wrongbook-empty">
      <div class="wrongbook-empty-title">暂时没有错题</div>
      <p>去每日学习内容里的「综合知识」练习小节作答，答错的题会自动出现在这里。</p>
      <router-link to="/" class="wrongbook-empty-btn">去学习</router-link>
    </div>

    <template v-else>
      <div class="wrongbook-summary">
        共 <strong>{{ data.total }}</strong> 道错题，分布在
        <strong>{{ data.groups.length }}</strong> 篇学习内容中
      </div>

      <section v-for="group in data.groups" :key="group.document_id" class="wrongbook-group">
        <div class="wrongbook-group-head">
          <div class="wrongbook-group-info">
            <span v-if="group.chapter_code" class="wrongbook-chapter">
              {{ group.chapter_code }} {{ group.chapter_title }}
            </span>
            <router-link
              class="wrongbook-doc-link"
              :to="`/documents/${group.document_id}`"
            >
              {{ group.document_title }}
            </router-link>
          </div>
          <span class="wrongbook-group-count">{{ group.questions.length }} 题</span>
        </div>
        <QuizPanel
          mode="wrongbook"
          :questions="group.questions"
          @resolved="removeLocal(group, $event)"
          @remove="removeFromBook(group, $event)"
        />
      </section>
    </template>
  </div>
</template>
