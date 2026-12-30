<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import { deleteNote, fetchMyNotes, updateNote } from '@/api'
import { apiErrorMessage } from '@/api/http'
import type { NoteCategory, UserNoteListItem } from '@/types'

const CATEGORIES: NoteCategory[] = ['考点', '必备', '易错', '疑问', '待复习', '其他']
const CATEGORY_CLASS: Record<NoteCategory, string> = {
  考点: 'note-cat-key',
  必备: 'note-cat-must',
  易错: 'note-cat-error',
  疑问: 'note-cat-question',
  待复习: 'note-cat-review',
  其他: 'note-cat-other',
}
const CATEGORY_DOT: Record<NoteCategory, string> = {
  考点: '#e0a800',
  必备: '#d9480f',
  易错: '#e03131',
  疑问: '#1c7ed6',
  待复习: '#7048e8',
  其他: '#868e96',
}

const loading = ref(true)
const loadError = ref('')
const notes = ref<UserNoteListItem[]>([])
const activeCategory = ref<'全部' | NoteCategory>('全部')
const keyword = ref('')

const editingId = ref<number | null>(null)
const editText = ref('')
const editCategory = ref<NoteCategory>('考点')
const saving = ref(false)

const counts = computed(() => {
  const result: Record<string, number> = { 全部: notes.value.length }
  for (const category of CATEGORIES) result[category] = 0
  for (const note of notes.value) {
    result[note.category] = (result[note.category] || 0) + 1
  }
  return result
})

const filteredNotes = computed(() => {
  const query = keyword.value.trim().toLowerCase()
  return notes.value.filter((note) => {
    if (activeCategory.value !== '全部' && note.category !== activeCategory.value) return false
    if (!query) return true
    return (
      note.note.toLowerCase().includes(query) ||
      note.quote.toLowerCase().includes(query) ||
      note.document_title.toLowerCase().includes(query)
    )
  })
})

function categoryClass(category: string) {
  return CATEGORY_CLASS[category as NoteCategory] || 'note-cat-other'
}

function docLink(note: UserNoteListItem) {
  return note.section_id
    ? `/documents/${note.document_id}#sec-${note.section_id}`
    : `/documents/${note.document_id}`
}

function formatTime(value: string) {
  const normalized = /[zZ]|[+-]\d{2}:?\d{2}$/.test(value) ? value : `${value}Z`
  const time = new Date(normalized).getTime()
  if (Number.isNaN(time)) return ''
  const diff = Date.now() - time
  if (diff < 60 * 1000) return '刚刚'
  if (diff < 60 * 60 * 1000) return `${Math.floor(diff / 60000)} 分钟前`
  if (diff < 24 * 60 * 60 * 1000) return `${Math.floor(diff / 3600000)} 小时前`
  if (diff < 7 * 24 * 60 * 60 * 1000) return `${Math.floor(diff / 86400000)} 天前`
  return new Date(normalized).toLocaleDateString('zh-CN')
}

async function load() {
  loading.value = true
  loadError.value = ''
  try {
    notes.value = await fetchMyNotes()
  } catch (error) {
    loadError.value = apiErrorMessage(error, '加载笔记失败')
  } finally {
    loading.value = false
  }
}

function startEdit(note: UserNoteListItem) {
  editingId.value = note.id
  editText.value = note.note
  editCategory.value = note.category
}

function cancelEdit() {
  editingId.value = null
  editText.value = ''
}

async function saveEdit(note: UserNoteListItem) {
  if (saving.value) return
  saving.value = true
  try {
    const updated = await updateNote(note.id, {
      note: editText.value,
      category: editCategory.value,
    })
    Object.assign(note, {
      note: updated.note,
      category: updated.category,
      color: updated.color,
      updated_at: updated.updated_at,
    })
    editingId.value = null
    ElMessage.success('笔记已保存')
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存笔记失败'))
  } finally {
    saving.value = false
  }
}

async function remove(note: UserNoteListItem) {
  try {
    await ElMessageBox.confirm('删除后无法恢复，确定删除这条笔记吗？', '删除笔记', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await deleteNote(note.id)
    notes.value = notes.value.filter((item) => item.id !== note.id)
    if (editingId.value === note.id) cancelEdit()
    ElMessage.success('笔记已删除')
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '删除笔记失败'))
  }
}

function exportMarkdown() {
  const list = filteredNotes.value
  if (!list.length) return
  const lines: string[] = ['# 我的笔记', '', `导出时间：${new Date().toLocaleString('zh-CN')}`, '']
  for (const category of CATEGORIES) {
    const group = list.filter((note) => note.category === category)
    if (!group.length) continue
    lines.push(`## ${category}`, '')
    for (const note of group) {
      const source = note.section_title
        ? `${note.document_title} · ${note.section_title}`
        : note.document_title
      lines.push(`### ${source}`, '')
      lines.push(`> ${note.quote.replace(/\n/g, '\n> ')}`, '')
      if (note.note.trim()) lines.push(note.note.trim(), '')
    }
  }
  const blob = new Blob([lines.join('\n')], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  const today = new Date().toISOString().slice(0, 10)
  link.href = url
  link.download = `我的笔记_${today}.md`
  link.click()
  URL.revokeObjectURL(url)
}

onMounted(load)
</script>

<template>
  <div class="notes-page">
    <section class="notes-head">
      <div class="notes-head-top">
        <div>
          <h1>我的笔记</h1>
          <p>把散落在各篇文档里的笔记集中起来，按分类复习，随时跳回原文</p>
        </div>
        <el-button v-if="notes.length" plain @click="exportMarkdown">导出 Markdown</el-button>
      </div>
      <div class="notes-filter-row">
        <div class="type-pills">
          <button
            class="type-pill"
            :class="{ active: activeCategory === '全部' }"
            @click="activeCategory = '全部'"
          >
            全部<span class="notes-pill-count">{{ counts['全部'] }}</span>
          </button>
          <button
            v-for="category in CATEGORIES"
            :key="category"
            class="type-pill"
            :class="{ active: activeCategory === category }"
            @click="activeCategory = category"
          >
            <span class="note-cat-dot" :style="{ background: CATEGORY_DOT[category] }"></span>
            {{ category }}<span class="notes-pill-count">{{ counts[category] || 0 }}</span>
          </button>
        </div>
        <el-input
          v-model="keyword"
          clearable
          placeholder="搜索笔记内容、摘录或文档名"
          class="notes-search"
        />
      </div>
    </section>

    <div v-if="loading" class="page-loading">
      <el-skeleton :rows="6" animated />
    </div>

    <div v-else-if="loadError" class="notes-error">
      <span>{{ loadError }}</span>
      <el-button @click="load">重试</el-button>
    </div>

    <div v-else-if="!notes.length" class="notes-empty">
      <div class="notes-empty-title">还没有笔记</div>
      <p>阅读文档时选中文字即可添加笔记，支持考点、易错、待复习等分类。</p>
      <router-link to="/" class="notes-empty-btn">去学习</router-link>
    </div>

    <div v-else-if="!filteredNotes.length" class="notes-empty">
      <div class="notes-empty-title">没有匹配的笔记</div>
      <p>换个关键词，或切换到其他分类看看。</p>
    </div>

    <div v-else class="notes-grid">
      <article
        v-for="note in filteredNotes"
        :key="note.id"
        class="my-note-card"
        :class="`note-card-${note.color}`"
      >
        <template v-if="editingId === note.id">
          <div class="my-note-edit-cats">
            <button
              v-for="category in CATEGORIES"
              :key="category"
              class="note-cat-pill"
              :class="{ active: editCategory === category }"
              type="button"
              @click="editCategory = category"
            >
              <span class="note-cat-dot" :style="{ background: CATEGORY_DOT[category] }"></span>
              {{ category }}
            </button>
          </div>
          <el-input
            v-model="editText"
            type="textarea"
            :rows="3"
            maxlength="2000"
            show-word-limit
            placeholder="补充你的理解、易错点或复习提示"
          />
          <div class="my-note-actions">
            <el-button type="primary" size="small" :loading="saving" @click="saveEdit(note)">
              保存
            </el-button>
            <el-button size="small" @click="cancelEdit">取消</el-button>
          </div>
        </template>
        <template v-else>
          <div class="my-note-top">
            <span class="note-cat-badge" :class="categoryClass(note.category)">
              {{ note.category }}
            </span>
            <span class="my-note-time">{{ formatTime(note.updated_at) }}</span>
          </div>
          <blockquote class="my-note-quote">{{ note.quote }}</blockquote>
          <p v-if="note.note" class="my-note-text">{{ note.note }}</p>
          <p v-else class="my-note-text my-note-text-empty">（未填写笔记内容）</p>
          <div class="my-note-footer">
            <router-link class="my-note-source" :to="docLink(note)">
              <span v-if="note.chapter_code" class="my-note-chapter">{{ note.chapter_code }}</span>
              {{ note.document_title }}
              <span v-if="note.section_title" class="my-note-section">· {{ note.section_title }}</span>
            </router-link>
            <div class="my-note-actions">
              <button type="button" class="my-note-action" @click="startEdit(note)">编辑</button>
              <button type="button" class="my-note-action danger" @click="remove(note)">删除</button>
            </div>
          </div>
        </template>
      </article>
    </div>
  </div>
</template>
