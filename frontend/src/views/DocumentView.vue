<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  createDocumentNote,
  deleteNote,
  fetchDocument,
  fetchDocumentNotes,
  fetchDocumentProgress,
  fetchStudySummary,
  reportStudyTime,
  saveDocumentProgress,
  updateNote,
} from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import QuizPanel from '@/components/QuizPanel.vue'
import type {
  DocumentDetail,
  DocumentProgressIn,
  DocumentProgressOut,
  NoteCategory,
  NoteColor,
  StudySummaryOut,
  UserNoteOut,
} from '@/types'
import { renderHighlight } from '@/utils/markdown'

const route = useRoute()
const loading = ref(true)
const detail = ref<DocumentDetail | null>(null)
const activeSectionId = ref<number | null>(null)
const activeType = ref('全部')
const outlineRef = ref<HTMLElement | null>(null)
const articleRef = ref<HTMLElement | null>(null)
const highlightsAsideRef = ref<HTMLElement | null>(null)
const noteListRef = ref<HTMLElement | null>(null)
const noteMenuRef = ref<HTMLElement | null>(null)
const noteMenuInputRef = ref<HTMLTextAreaElement | null>(null)
const mobilePanel = ref<'outline' | 'side' | null>(null)
const touchMode = ref(false)
const selectionNoteBtn = ref({ visible: false, x: 0, y: 0 })

const HIGHLIGHT_TYPES = ['口诀', '考点', '易错', '辨析', '公式']

/* ---------- 阅读体验：字号 / 行距 / 专注模式 ---------- */

const FONT_SIZES = [14, 15, 15.5, 16.5, 18]
const LINE_HEIGHTS = [1.6, 1.85, 2.1]
const fontSize = ref(15.5)
const lineHeight = ref(1.85)
const focusMode = ref(false)

function loadReadingPrefs() {
  try {
    const raw = localStorage.getItem('rk_reading_prefs')
    if (raw) {
      const prefs = JSON.parse(raw)
      if (FONT_SIZES.includes(Number(prefs.fontSize))) fontSize.value = Number(prefs.fontSize)
      if (LINE_HEIGHTS.includes(Number(prefs.lineHeight))) {
        lineHeight.value = Number(prefs.lineHeight)
      }
    }
    focusMode.value = localStorage.getItem('rk_focus_mode') === '1'
  } catch {
    // 忽略本地配置读取异常
  }
}

function saveReadingPrefs() {
  try {
    localStorage.setItem(
      'rk_reading_prefs',
      JSON.stringify({ fontSize: fontSize.value, lineHeight: lineHeight.value }),
    )
  } catch {
    // 忽略本地配置写入异常
  }
}

function resetReadingPrefs() {
  fontSize.value = 15.5
  lineHeight.value = 1.85
}

function toggleFocusMode() {
  focusMode.value = !focusMode.value
  try {
    localStorage.setItem('rk_focus_mode', focusMode.value ? '1' : '0')
  } catch {
    // 忽略本地配置写入异常
  }
}

watch([fontSize, lineHeight], saveReadingPrefs)

loadReadingPrefs()

// 预计阅读时间：按每分钟约 400 字估算
const readingMinutes = computed(() => {
  if (!detail.value) return 0
  const text = [
    detail.value.intro_md || '',
    ...detail.value.sections.map((sec) => sec.content_md || ''),
  ].join('')
  const chars = text.replace(/\s+/g, '').length
  return chars ? Math.max(1, Math.round(chars / 400)) : 0
})

// 含【答案】的小节视为练习小节，默认渲染为在线答题
const rawQuizSections = ref<Set<number>>(new Set())

function isQuizSection(sec: { content_md: string }) {
  return (sec.content_md.match(/【答案】/g) || []).length >= 3
}

function showQuizRaw(sectionId: number) {
  return rawQuizSections.value.has(sectionId)
}

function toggleQuizRaw(sectionId: number) {
  const next = new Set(rawQuizSections.value)
  if (next.has(sectionId)) next.delete(sectionId)
  else next.add(sectionId)
  rawQuizSections.value = next
}

const availableTypes = computed(() => {
  const present = new Set((detail.value?.highlights || []).map((item) => item.type))
  return ['全部', ...HIGHLIGHT_TYPES.filter((type) => present.has(type))]
})

const filteredHighlights = computed(() => {
  const list = detail.value?.highlights || []
  if (activeType.value === '全部') return list
  return list.filter((item) => item.type === activeType.value)
})

/* ---------- 用户笔记 ---------- */

interface NoteScope {
  container: HTMLElement
  sectionId: number | null
}

interface PendingSelection {
  sectionId: number | null
  start: number
  end: number
  quote: string
}

interface ResolvedRange {
  start: number
  end: number
  noteId: number
  color: NoteColor
}

const MAX_QUOTE_LEN = 1000
const MAX_NOTE_LEN = 2000
const NOTE_CATEGORIES: NoteCategory[] = ['考点', '必备', '易错', '疑问', '待复习', '其他']
// 分类与标记颜色一一对应，看到颜色即可判断笔记类型
const CATEGORY_COLORS: Record<NoteCategory, NoteColor> = {
  考点: 'yellow',
  必备: 'orange',
  易错: 'red',
  疑问: 'blue',
  待复习: 'purple',
  其他: 'gray',
}
const COLOR_LABELS: Record<NoteColor, string> = {
  yellow: '黄色',
  orange: '橙色',
  red: '红色',
  gray: '灰色',
  green: '绿色',
  blue: '蓝色',
  pink: '粉色',
  purple: '紫色',
}

const notes = ref<UserNoteOut[]>([])
const sideTab = ref<'highlights' | 'notes'>('highlights')
const activeNoteId = ref<number | null>(null)
const editingNoteId = ref<number | null>(null)
const editingNoteText = ref('')
const editingNoteCategory = ref<NoteCategory>('考点')
const activeNoteCategory = ref<'全部' | NoteCategory>('全部')
const noteBusyId = ref<number | null>(null)

const menuOpen = ref(false)
const menuX = ref(0)
const menuY = ref(0)
const menuCategory = ref<NoteCategory>('考点')
const menuText = ref('')
const menuQuote = ref('')
const menuSaving = ref(false)
let pendingSelection: PendingSelection | null = null
let touchSelection: PendingSelection | null = null
let selectionButtonTimer: number | undefined

const menuCategoryColor = computed(() => categoryColor(menuCategory.value))
const menuCategoryColorLabel = computed(() => COLOR_LABELS[menuCategoryColor.value])

/* ---------- 学习时长统计（学习排行榜数据来源） ---------- */

const STUDY_FLUSH_SECONDS = 15
// 单次学习不足 1 分钟不记录，避免只是打开页面被计入排行榜
const STUDY_MIN_SESSION_SECONDS = 60
const STUDY_IDLE_MS = 5 * 60 * 1000
const STUDY_ACTIVITY_EVENTS = ['mousemove', 'mousedown', 'keydown', 'scroll', 'touchstart', 'wheel']

const studySummary = ref<StudySummaryOut | null>(null)
const studyPending = ref(0)
const studySession = ref(0)
let studyDocId: number | null = null
let studyTimer: number | undefined
let studyLastActivityAt = Date.now()

const studyTodaySeconds = computed(
  () => (studySummary.value?.today_seconds ?? 0) + studyPending.value,
)
const studyDocSeconds = computed(
  () => (studySummary.value?.document_seconds ?? 0) + studyPending.value,
)

function formatStudyDuration(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  if (total < 60) return `${total} 秒`
  const minutes = Math.floor(total / 60)
  if (minutes < 60) return `${minutes} 分钟`
  const hours = Math.floor(minutes / 60)
  const restMinutes = minutes % 60
  return restMinutes ? `${hours} 小时 ${restMinutes} 分钟` : `${hours} 小时`
}

function formatStudyClock(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const secs = total % 60
  const pad = (value: number) => String(value).padStart(2, '0')
  return hours > 0
    ? `${pad(hours)}:${pad(minutes)}:${pad(secs)}`
    : `${pad(minutes)}:${pad(secs)}`
}

function markStudyActivity() {
  studyLastActivityAt = Date.now()
}

function tickStudy() {
  if (studyDocId == null) return
  if (document.visibilityState !== 'visible') return
  if (Date.now() - studyLastActivityAt >= STUDY_IDLE_MS) return
  studyPending.value += 1
  studySession.value += 1
  if (
    studySession.value >= STUDY_MIN_SESSION_SECONDS &&
    studyPending.value >= STUDY_FLUSH_SECONDS
  ) {
    void flushStudyTime()
  }
}

function flushStudyTime(): Promise<void> {
  const docId = studyDocId
  const seconds = studyPending.value
  if (docId == null || seconds <= 0) return Promise.resolve()
  if (!hasLogin()) return Promise.resolve()
  if (studySession.value < STUDY_MIN_SESSION_SECONDS) return Promise.resolve()
  studyPending.value = 0
  return reportStudyTime(docId, seconds)
    .then((res) => {
      if (studyDocId === docId) studySummary.value = res
    })
    .catch(() => {
      if (studyDocId === docId) studyPending.value += seconds
    })
}

function flushStudyTimeOnUnload() {
  if (studySession.value < STUDY_MIN_SESSION_SECONDS) return
  const docId = studyDocId
  const seconds = studyPending.value
  if (docId == null || seconds <= 0) return
  const token = localStorage.getItem('rk_token')
  if (!token) return
  studyPending.value = 0
  try {
    void fetch('/api/study/heartbeat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({ document_id: docId, seconds }),
      keepalive: true,
    }).catch(() => undefined)
  } catch {
    studyPending.value += seconds
  }
}

function onStudyVisibilityChange() {
  if (document.visibilityState === 'hidden') {
    void flushStudyTime()
  } else {
    markStudyActivity()
  }
}

/* ---------- 阅读进度（按用户记录，下次打开恢复上次位置） ---------- */

// 视口阅读线距顶部距离，略低于吸顶导航
const READING_LINE_PX = 96
const PROGRESS_SAVE_DELAY = 800

let progressDocId: number | null = null
let progressEnabled = false
let progressSaving = false
let progressTimer: number | undefined
let restoreTimers: number[] = []
let restorePending = false
let restoreUserMoved = false

function hasLogin(): boolean {
  return Boolean(localStorage.getItem('rk_token'))
}

// 游客可阅读正文与速记，但不加载/保存任何个人数据
const loggedIn = ref(hasLogin())

function currentProgress(): DocumentProgressIn {
  const maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight)
  const documentRatio = maxScroll > 0 ? Math.min(1, Math.max(0, window.scrollY / maxScroll)) : 0
  const sections = Array.from(document.querySelectorAll<HTMLElement>('.doc-section'))
  let target: HTMLElement | null = null
  for (const section of sections) {
    if (section.getBoundingClientRect().top <= READING_LINE_PX) target = section
    else break
  }
  if (!target) {
    return { section_id: null, section_ratio: 0, document_ratio: documentRatio }
  }
  const id = Number(target.id.replace('sec-', ''))
  const height = target.offsetHeight || 1
  const offset = READING_LINE_PX - target.getBoundingClientRect().top
  const sectionRatio = Math.min(1, Math.max(0, offset / height))
  return {
    section_id: Number.isNaN(id) ? null : id,
    section_ratio: Math.round(sectionRatio * 10000) / 10000,
    document_ratio: Math.round(documentRatio * 10000) / 10000,
  }
}

async function flushProgress() {
  window.clearTimeout(progressTimer)
  const docId = progressDocId
  if (!progressEnabled || docId == null || progressSaving || !hasLogin()) return
  const payload = currentProgress()
  progressSaving = true
  try {
    await saveDocumentProgress(docId, payload)
  } catch {
    // 保存失败不打断阅读，下次滚动会再次尝试
  } finally {
    progressSaving = false
  }
}

function scheduleProgressSave() {
  if (!progressEnabled || progressDocId == null || !hasLogin()) return
  window.clearTimeout(progressTimer)
  progressTimer = window.setTimeout(() => {
    void flushProgress()
  }, PROGRESS_SAVE_DELAY)
}

function flushProgressOnUnload() {
  const docId = progressDocId
  if (!progressEnabled || docId == null) return
  const token = localStorage.getItem('rk_token')
  if (!token) return
  const payload = currentProgress()
  try {
    void fetch(`/api/documents/${docId}/progress`, {
      method: 'PUT',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(payload),
      keepalive: true,
    }).catch(() => undefined)
  } catch {
    // 忽略页面关闭时的保存失败
  }
}

function applySavedProgress(saved: DocumentProgressOut): boolean {
  if (!saved || !saved.updated_at) return false
  if (saved.section_id != null) {
    const el = document.getElementById(`sec-${saved.section_id}`)
    if (el) {
      const absTop = el.getBoundingClientRect().top + window.scrollY
      const height = el.offsetHeight || 1
      const target = absTop + saved.section_ratio * height - READING_LINE_PX
      window.scrollTo({ top: Math.max(0, target), behavior: 'auto' })
      return true
    }
  }
  const maxScroll = Math.max(0, document.documentElement.scrollHeight - window.innerHeight)
  window.scrollTo({ top: Math.max(0, saved.document_ratio * maxScroll), behavior: 'auto' })
  return true
}

function restoreSavedProgress(saved: DocumentProgressOut, docId: number) {
  if (!applySavedProgress(saved)) return
  restorePending = true
  restoreUserMoved = false
  // 图表等异步内容渲染后页面高度可能变化，用户未主动滚动时再校正位置
  const reapply = () => {
    if (progressDocId !== docId || restoreUserMoved) return
    applySavedProgress(saved)
  }
  restoreTimers = [
    window.setTimeout(reapply, 350),
    window.setTimeout(() => {
      reapply()
      if (progressDocId === docId) restorePending = false
    }, 900),
  ]
}

function cancelRestoreOnUserMove() {
  if (restorePending) restoreUserMoved = true
}

const availableNoteCategories = computed(
  () =>
    ['全部', ...NOTE_CATEGORIES.filter((item) => notes.value.some((note) => note.category === item))] as Array<
      '全部' | NoteCategory
    >,
)

const filteredNotes = computed(() => {
  if (activeNoteCategory.value === '全部') return notes.value
  return notes.value.filter((item) => item.category === activeNoteCategory.value)
})

function categoryColor(category: NoteCategory | string): NoteColor {
  return CATEGORY_COLORS[category as NoteCategory] || 'yellow'
}

function lastNoteCategory(): NoteCategory {
  try {
    const saved = localStorage.getItem('rk_note_category') as NoteCategory | null
    if (saved && NOTE_CATEGORIES.includes(saved)) return saved
  } catch {
    // 忽略本地存储不可用
  }
  return '考点'
}

function rememberNoteCategory(category: NoteCategory) {
  try {
    localStorage.setItem('rk_note_category', category)
  } catch {
    // 忽略本地存储不可用
  }
}

function categoryClass(category: string) {
  const map: Record<string, string> = {
    考点: 'key',
    必备: 'must',
    易错: 'error',
    疑问: 'question',
    待复习: 'review',
    其他: 'other',
  }
  return map[category] || 'other'
}

function orderNotes(list: UserNoteOut[]): UserNoteOut[] {
  const sectionOrder = new Map<number, number>()
  ;(detail.value?.sections || []).forEach((sec, index) => sectionOrder.set(sec.id, index))
  return [...list].sort((a, b) => {
    const sa = a.section_id == null ? -1 : sectionOrder.get(a.section_id) ?? 9999
    const sb = b.section_id == null ? -1 : sectionOrder.get(b.section_id) ?? 9999
    return sa - sb || a.start_offset - b.start_offset || a.id - b.id
  })
}

function collectTextNodes(container: HTMLElement): Text[] {
  const walker = document.createTreeWalker(container, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      const parent = node.parentElement
      if (parent && parent.closest('.mermaid-block')) return NodeFilter.FILTER_REJECT
      return NodeFilter.FILTER_ACCEPT
    },
  })
  const result: Text[] = []
  let node = walker.nextNode()
  while (node) {
    result.push(node as Text)
    node = walker.nextNode()
  }
  return result
}

function findNoteScope(node: Node | null): NoteScope | null {
  if (!node) return null
  const el = node.nodeType === Node.ELEMENT_NODE ? (node as Element) : node.parentElement
  if (!el) return null
  const scopeEl = el.closest<HTMLElement>('[data-note-scope]')
  if (!scopeEl) return null
  // 整个小节范围（包含小节标题与正文）都允许做笔记
  if (!scopeEl.contains(node)) return null
  const raw = scopeEl.dataset.noteScope
  const sectionId = raw && raw !== 'intro' ? Number(raw) : null
  return { container: scopeEl, sectionId: sectionId != null && !Number.isNaN(sectionId) ? sectionId : null }
}

function boundaryOffset(textNodes: Text[], node: Node, offset: number): number {
  if (node.nodeType === Node.TEXT_NODE) {
    let total = 0
    for (const textNode of textNodes) {
      if (textNode === node) return total + Math.min(Math.max(offset, 0), textNode.data.length)
      total += textNode.data.length
    }
    return -1
  }
  // 元素边界：累计位于该边界之前的文本节点长度
  let total = 0
  const boundary = document.createRange()
  boundary.setStart(node, offset)
  boundary.collapse(true)
  for (const textNode of textNodes) {
    const relation = boundary.comparePoint(textNode, 0)
    if (relation > 0) break
    total += textNode.data.length
  }
  return total
}

function unwrapNoteMarks(container: HTMLElement) {
  const marks = Array.from(container.querySelectorAll<HTMLElement>('mark.user-note-mark'))
  for (const mark of marks) {
    const parent = mark.parentNode
    if (!parent) continue
    while (mark.firstChild) parent.insertBefore(mark.firstChild, mark)
    parent.removeChild(mark)
  }
}

function resolveNoteRange(note: UserNoteOut, fullText: string): { start: number; end: number } | null {
  const quote = note.quote || ''
  if (!quote) return null
  const len = fullText.length
  const start = Math.max(0, Math.min(note.start_offset, len))
  const end = Math.max(0, Math.min(note.end_offset, len))
  if (end > start && fullText.slice(start, end) === quote) return { start, end }
  // 文档渲染变化时按原文回退定位；多处出现时取离原偏移最近的一处
  let best = -1
  let bestDist = Number.POSITIVE_INFINITY
  let from = 0
  while (from <= len) {
    const idx = fullText.indexOf(quote, from)
    if (idx === -1) break
    const dist = Math.abs(idx - note.start_offset)
    if (dist < bestDist) {
      best = idx
      bestDist = dist
    }
    from = idx + 1
  }
  if (best >= 0) return { start: best, end: best + quote.length }
  return null
}

function buildSegments(scopeNotes: UserNoteOut[], fullText: string): ResolvedRange[] {
  const ranges: ResolvedRange[] = []
  for (const note of scopeNotes) {
    const range = resolveNoteRange(note, fullText)
    if (!range) continue
    ranges.push({ start: range.start, end: range.end, noteId: note.id, color: note.color })
  }
  if (!ranges.length) return []
  // 后创建的笔记优先覆盖重叠区域
  ranges.sort((a, b) => a.noteId - b.noteId)
  const points = Array.from(new Set(ranges.flatMap((item) => [item.start, item.end]))).sort(
    (a, b) => a - b,
  )
  const segments: ResolvedRange[] = []
  for (let i = 0; i < points.length - 1; i += 1) {
    const start = points[i]
    const end = points[i + 1]
    if (end <= start) continue
    let owner: ResolvedRange | null = null
    for (const range of ranges) {
      if (range.start <= start && range.end >= end) owner = range
    }
    if (!owner) continue
    const prev = segments[segments.length - 1]
    if (prev && prev.end === start && prev.noteId === owner.noteId) {
      prev.end = end
    } else {
      segments.push({ start, end, noteId: owner.noteId, color: owner.color })
    }
  }
  return segments
}

function wrapSegments(textNodes: Text[], segments: ResolvedRange[]) {
  let cursor = 0
  for (const node of textNodes) {
    const nodeStart = cursor
    const nodeEnd = cursor + node.data.length
    cursor = nodeEnd
    if (!node.data.length) continue
    const overlapping = segments.filter((seg) => seg.end > nodeStart && seg.start < nodeEnd)
    if (!overlapping.length) continue
    const fragment = document.createDocumentFragment()
    let localPos = nodeStart
    for (const seg of overlapping) {
      const segStart = Math.max(seg.start, nodeStart)
      const segEnd = Math.min(seg.end, nodeEnd)
      if (segEnd <= segStart) continue
      if (segStart > localPos) {
        fragment.appendChild(
          document.createTextNode(node.data.slice(localPos - nodeStart, segStart - nodeStart)),
        )
      }
      const mark = document.createElement('mark')
      mark.className = `user-note-mark note-color-${seg.color}`
      mark.dataset.noteId = String(seg.noteId)
      mark.textContent = node.data.slice(segStart - nodeStart, segEnd - nodeStart)
      fragment.appendChild(mark)
      localPos = segEnd
    }
    if (localPos < nodeEnd) {
      fragment.appendChild(document.createTextNode(node.data.slice(localPos - nodeStart)))
    }
    node.parentNode?.replaceChild(fragment, node)
  }
}

function applyNoteMarks(container: HTMLElement, scopeNotes: UserNoteOut[]) {
  unwrapNoteMarks(container)
  container.normalize()
  if (!scopeNotes.length) return
  const textNodes = collectTextNodes(container)
  const fullText = textNodes.map((node) => node.data).join('')
  if (!fullText) return
  const segments = buildSegments(scopeNotes, fullText)
  if (!segments.length) return
  wrapSegments(textNodes, segments)
}

async function refreshNoteMarks() {
  await nextTick()
  const article = articleRef.value
  if (!article) return
  article.querySelectorAll<HTMLElement>('[data-note-scope]').forEach((scopeEl) => {
    const raw = scopeEl.dataset.noteScope
    const sectionId = raw && raw !== 'intro' ? Number(raw) : null
    const scopeNotes = notes.value.filter((note) => note.section_id === sectionId)
    applyNoteMarks(scopeEl, scopeNotes)
  })
}

function switchSideTab(tab: 'highlights' | 'notes') {
  sideTab.value = tab
  if (highlightsAsideRef.value) highlightsAsideRef.value.scrollTop = 0
}

function closeNoteMenu() {
  menuOpen.value = false
  menuSaving.value = false
  pendingSelection = null
  window.getSelection()?.removeAllRanges()
  hideSelectionNoteButton()
}

type SelectionPayload =
  | { status: 'ok'; pending: PendingSelection; rect: DOMRect }
  | { status: 'cross' }
  | { status: 'too-long' }
  | { status: 'none' }

function extractSelectionPayload(): SelectionPayload {
  const selection = window.getSelection()
  if (!selection || selection.isCollapsed || selection.rangeCount === 0) return { status: 'none' }
  const range = selection.getRangeAt(0)
  const startScope = findNoteScope(range.startContainer)
  const endScope = findNoteScope(range.endContainer)
  if (!startScope || !endScope) return { status: 'none' }
  if (startScope.container !== endScope.container) return { status: 'cross' }
  const textNodes = collectTextNodes(startScope.container)
  const fullText = textNodes.map((node) => node.data).join('')
  let start = boundaryOffset(textNodes, range.startContainer, range.startOffset)
  let end = boundaryOffset(textNodes, range.endContainer, range.endOffset)
  if (start < 0 || end < 0 || end <= start) return { status: 'none' }
  start = Math.max(0, Math.min(start, fullText.length))
  end = Math.max(0, Math.min(end, fullText.length))
  // 去掉选区首尾空白，避免颜色标记带出换行或空格
  let quote = fullText.slice(start, end)
  const leading = quote.length - quote.trimStart().length
  quote = quote.trim()
  if (!quote) return { status: 'none' }
  start += leading
  end = start + quote.length
  if (quote.length > MAX_QUOTE_LEN) return { status: 'too-long' }
  return {
    status: 'ok',
    pending: { sectionId: startScope.sectionId, start, end, quote },
    rect: range.getBoundingClientRect(),
  }
}

function scheduleSelectionNoteButton() {
  window.clearTimeout(selectionButtonTimer)
  selectionButtonTimer = window.setTimeout(updateSelectionNoteButton, 80)
}

function updateSelectionNoteButton() {
  if (!hasLogin() || !touchMode.value || menuOpen.value) {
    hideSelectionNoteButton()
    return
  }
  const result = extractSelectionPayload()
  if (result.status !== 'ok') {
    hideSelectionNoteButton()
    return
  }
  touchSelection = result.pending
  const rect = result.rect
  const buttonWidth = 84
  const buttonHeight = 34
  let x = rect.left + rect.width / 2 - buttonWidth / 2
  x = Math.max(12, Math.min(x, window.innerWidth - buttonWidth - 12))
  let y = rect.top - buttonHeight - 10
  if (y < 12) y = rect.bottom + 10
  y = Math.max(12, Math.min(y, window.innerHeight - buttonHeight - 12))
  selectionNoteBtn.value = { visible: true, x, y }
}

function hideSelectionNoteButton() {
  window.clearTimeout(selectionButtonTimer)
  if (selectionNoteBtn.value.visible) {
    selectionNoteBtn.value = { ...selectionNoteBtn.value, visible: false }
  }
  touchSelection = null
}

function openNoteMenuFromTouchSelection() {
  const pending = touchSelection
  if (!pending) return
  const { x, y } = selectionNoteBtn.value
  hideSelectionNoteButton()
  void openNoteMenu(pending, x, Math.min(y + 44, window.innerHeight - 120))
}

async function openNoteMenu(pending: PendingSelection, x: number, y: number) {
  hideSelectionNoteButton()
  pendingSelection = pending
  menuQuote.value = pending.quote
  menuText.value = ''
  menuCategory.value = lastNoteCategory()
  menuSaving.value = false
  menuX.value = x
  menuY.value = y
  menuOpen.value = true
  await nextTick()
  if (!menuOpen.value) return
  const menu = noteMenuRef.value
  if (menu) {
    const rect = menu.getBoundingClientRect()
    const maxX = Math.max(12, window.innerWidth - rect.width - 12)
    const maxY = Math.max(12, window.innerHeight - rect.height - 12)
    menuX.value = Math.min(Math.max(12, x), maxX)
    menuY.value = Math.min(Math.max(12, y), maxY)
  }
  // 选中文字后直接聚焦笔记输入框，可直接开始输入
  noteMenuInputRef.value?.focus()
}

function onArticleContextMenu(event: MouseEvent) {
  // 游客不提供笔记相关操作，保留浏览器原生右键菜单
  if (!hasLogin()) return
  if (menuOpen.value) {
    // 笔记编辑框已打开时，拦截浏览器原生右键菜单，避免打断输入
    event.preventDefault()
    return
  }
  // 触屏 / 移动端保留系统原生的选词、复制粘贴菜单，改用选区旁的「记笔记」按钮
  if (touchMode.value) return
  const result = extractSelectionPayload()
  if (result.status === 'ok') {
    event.preventDefault()
    event.stopPropagation()
    void openNoteMenu(result.pending, event.clientX, event.clientY)
    return
  }
  if (result.status === 'cross') {
    event.preventDefault()
    ElMessage.warning('请在同一小节内选择文字后再添加笔记')
    return
  }
  if (result.status === 'too-long') {
    event.preventDefault()
    ElMessage.warning(`单条笔记最多选择 ${MAX_QUOTE_LEN} 字`)
    return
  }
  // 未选中文字时，右击已有标记则定位对应笔记
  const target = event.target as HTMLElement | null
  const mark = target?.closest<HTMLElement>('mark.user-note-mark')
  if (mark) {
    event.preventDefault()
    const noteId = Number(mark.dataset.noteId)
    if (!Number.isNaN(noteId)) activateNote(noteId)
  }
}

function onArticleClick(event: MouseEvent) {
  const target = event.target as HTMLElement | null
  const mark = target?.closest<HTMLElement>('mark.user-note-mark')
  if (!mark) return
  const selection = window.getSelection()
  if (selection && !selection.isCollapsed) return
  const noteId = Number(mark.dataset.noteId)
  if (!Number.isNaN(noteId)) activateNote(noteId)
}

function onGlobalPointerDown(event: PointerEvent) {
  if (!menuOpen.value) return
  const menu = noteMenuRef.value
  if (menu && event.target instanceof Node && menu.contains(event.target)) return
  closeNoteMenu()
}

function onGlobalKeydown(event: KeyboardEvent) {
  if (event.key !== 'Escape') return
  if (menuOpen.value) closeNoteMenu()
  if (editingNoteId.value != null) cancelEditNote()
  if (mobilePanel.value) closeMobilePanel()
}

function isNarrowScreen() {
  return window.matchMedia('(max-width: 920px)').matches
}

function openMobilePanel(panel: 'outline' | 'side', tab?: 'highlights' | 'notes') {
  if (tab) sideTab.value = tab
  mobilePanel.value = panel
}

function closeMobilePanel() {
  mobilePanel.value = null
}

function isTouchOrNarrow() {
  return (
    window.matchMedia('(max-width: 920px)').matches ||
    window.matchMedia('(pointer: coarse)').matches
  )
}

function onWindowResize() {
  touchMode.value = isTouchOrNarrow()
  if (!isNarrowScreen() && mobilePanel.value) closeMobilePanel()
  if (!touchMode.value) {
    hideSelectionNoteButton()
  } else {
    scheduleSelectionNoteButton()
  }
}

async function saveNoteFromMenu() {
  const selection = pendingSelection
  const docId = detail.value?.document.id
  if (!selection || !docId || menuSaving.value) return
  const text = menuText.value.trim()
  if (text.length > MAX_NOTE_LEN) {
    ElMessage.warning(`笔记内容最多 ${MAX_NOTE_LEN} 字`)
    return
  }
  menuSaving.value = true
  try {
    const created = await createDocumentNote(docId, {
      section_id: selection.sectionId,
      start_offset: selection.start,
      end_offset: selection.end,
      quote: selection.quote,
      note: text,
      category: menuCategory.value,
    })
    rememberNoteCategory(created.category)
    notes.value = orderNotes([...notes.value, created])
    closeNoteMenu()
    window.getSelection()?.removeAllRanges()
    sideTab.value = 'notes'
    activeNoteCategory.value = '全部'
    // 新建后不保持选中态，保证与刷新后的常态样式一致
    activeNoteId.value = null
    await refreshNoteMarks()
    await scrollNoteCardIntoView(created.id)
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存笔记失败'))
  } finally {
    menuSaving.value = false
  }
}

function replaceNote(updated: UserNoteOut) {
  notes.value = notes.value.map((item) => (item.id === updated.id ? updated : item))
}

function activateNote(noteId: number) {
  activeNoteId.value = noteId
  switchSideTab('notes')
  if (isNarrowScreen()) mobilePanel.value = 'side'
  void scrollNoteCardIntoView(noteId)
}

async function scrollNoteCardIntoView(noteId: number) {
  await nextTick()
  const card = noteListRef.value?.querySelector<HTMLElement>(`[data-note-card="${noteId}"]`)
  card?.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
}

async function jumpToNote(note: UserNoteOut) {
  activeNoteId.value = note.id
  if (mobilePanel.value) {
    closeMobilePanel()
    await nextTick()
  }
  const mark = articleRef.value?.querySelector<HTMLElement>(
    `mark.user-note-mark[data-note-id="${note.id}"]`,
  )
  mark?.scrollIntoView({ behavior: 'smooth', block: 'center' })
}

async function startEditNote(note: UserNoteOut) {
  editingNoteId.value = note.id
  editingNoteText.value = note.note
  editingNoteCategory.value = note.category
  // 卡片底部靠近侧栏边缘时，展开编辑区后滚动到保存按钮可见
  await nextTick()
  const actions = noteListRef.value?.querySelector<HTMLElement>(
    `[data-note-card="${note.id}"] .note-edit-actions`,
  )
  actions?.scrollIntoView({ block: 'nearest' })
}

function cancelEditNote() {
  editingNoteId.value = null
  editingNoteText.value = ''
  editingNoteCategory.value = '考点'
}

async function saveEditNote(note: UserNoteOut) {
  if (noteBusyId.value != null) return
  const text = editingNoteText.value.trim()
  if (text.length > MAX_NOTE_LEN) {
    ElMessage.warning(`笔记内容最多 ${MAX_NOTE_LEN} 字`)
    return
  }
  noteBusyId.value = note.id
  try {
    const updated = await updateNote(note.id, {
      note: text,
      category: editingNoteCategory.value,
    })
    replaceNote(updated)
    cancelEditNote()
    await refreshNoteMarks()
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存笔记失败'))
  } finally {
    noteBusyId.value = null
  }
}

async function removeNote(note: UserNoteOut) {
  try {
    await ElMessageBox.confirm('删除后正文中的颜色标记也会移除，确定删除这条笔记吗？', '删除笔记', {
      type: 'warning',
      confirmButtonText: '删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }
  if (noteBusyId.value != null) return
  noteBusyId.value = note.id
  try {
    await deleteNote(note.id)
    notes.value = notes.value.filter((item) => item.id !== note.id)
    if (activeNoteId.value === note.id) activeNoteId.value = null
    if (editingNoteId.value === note.id) cancelEditNote()
    await refreshNoteMarks()
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '删除笔记失败'))
  } finally {
    noteBusyId.value = null
  }
}

/* ---------- 原有目录 / 速记点逻辑 ---------- */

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

async function scrollToSection(sectionId: number, smooth = true) {
  if (mobilePanel.value) {
    closeMobilePanel()
    await nextTick()
  }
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
  // 切换文档前先提交上一篇未上报的学习时长
  await flushStudyTime()
  // 切换文档前保存上一篇的阅读位置并重置进度状态
  void flushProgress()
  window.clearTimeout(progressTimer)
  for (const timer of restoreTimers) window.clearTimeout(timer)
  restoreTimers = []
  restorePending = false
  progressDocId = null
  progressEnabled = false
  studyDocId = null
  studyPending.value = 0
  studySession.value = 0
  studySummary.value = null
  detail.value = null
  notes.value = []
  closeNoteMenu()
  closeMobilePanel()
  hideSelectionNoteButton()
  activeNoteId.value = null
  cancelEditNote()
  activeType.value = '全部'
  activeNoteCategory.value = '全部'
  activeSectionId.value = null
  sideTab.value = 'highlights'
  rawQuizSections.value = new Set()
  try {
    const [docResult, notesResult, studyResult, progressResult] = await Promise.allSettled([
      fetchDocument(String(route.params.id)),
      // 游客不加载笔记与学习统计
      loggedIn.value
        ? fetchDocumentNotes(String(route.params.id))
        : Promise.resolve<UserNoteOut[]>([]),
      loggedIn.value
        ? fetchStudySummary(String(route.params.id))
        : Promise.resolve<StudySummaryOut | null>(null),
      // 未登录用户不读取也不保存阅读进度
      hasLogin()
        ? fetchDocumentProgress(String(route.params.id))
        : Promise.resolve<DocumentProgressOut | null>(null),
    ])
    if (docResult.status === 'rejected') throw docResult.reason
    detail.value = docResult.value
    if (studyResult.status === 'fulfilled') {
      studySummary.value = studyResult.value
    }
    if (notesResult.status === 'fulfilled') {
      notes.value = orderNotes(notesResult.value)
    } else {
      ElMessage.error(apiErrorMessage(notesResult.reason, '加载笔记失败'))
    }
    studyDocId = docResult.value.document.id
    progressDocId = docResult.value.document.id
    studySession.value = 0
    studyLastActivityAt = Date.now()
    sideTab.value = notes.value.length ? 'notes' : 'highlights'
    loading.value = false
    await nextTick()
    setupObserver()
    await scrollToHash(false)
    await refreshNoteMarks()
    const savedProgress = progressResult.status === 'fulfilled' ? progressResult.value : null
    // 通过定位链接（#sec-xxx）进入时以链接为准，其余情况恢复上次阅读位置
    const hasSectionHash = route.hash.startsWith('#sec-')
    if (savedProgress && !hasSectionHash) {
      restoreSavedProgress(savedProgress, docResult.value.document.id)
    }
    progressEnabled = hasLogin()
    if (sideTab.value === 'notes' && notes.value.length) {
      highlightsAsideRef.value?.scrollTo({ top: 0 })
    }
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '加载文档失败'))
  } finally {
    loading.value = false
  }
}

watch(() => route.params.id, load)
watch(mobilePanel, (panel) => {
  document.body.classList.toggle('drawer-open', panel != null)
})
watch(notes, () => {
  if (
    activeNoteCategory.value !== '全部' &&
    !notes.value.some((item) => item.category === activeNoteCategory.value)
  ) {
    activeNoteCategory.value = '全部'
  }
})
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
onMounted(() => {
  touchMode.value = isTouchOrNarrow()
  document.addEventListener('pointerdown', onGlobalPointerDown)
  document.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('resize', onWindowResize)
  document.addEventListener('visibilitychange', onStudyVisibilityChange)
  document.addEventListener('selectionchange', scheduleSelectionNoteButton)
  window.addEventListener('touchend', scheduleSelectionNoteButton, { passive: true })
  window.addEventListener('scroll', scheduleSelectionNoteButton, true)
  window.addEventListener('scroll', scheduleProgressSave, { passive: true })
  window.addEventListener('pagehide', flushStudyTimeOnUnload)
  window.addEventListener('pagehide', flushProgressOnUnload)
  window.addEventListener('wheel', cancelRestoreOnUserMove, { passive: true })
  window.addEventListener('touchstart', cancelRestoreOnUserMove, { passive: true })
  window.addEventListener('pointerdown', cancelRestoreOnUserMove, { passive: true })
  window.addEventListener('keydown', cancelRestoreOnUserMove)
  for (const eventName of STUDY_ACTIVITY_EVENTS) {
    window.addEventListener(eventName, markStudyActivity, { passive: true })
  }
  studyTimer = window.setInterval(tickStudy, 1000)
  void load()
})
onBeforeUnmount(() => {
  observer?.disconnect()
  document.removeEventListener('pointerdown', onGlobalPointerDown)
  document.removeEventListener('keydown', onGlobalKeydown)
  window.removeEventListener('resize', onWindowResize)
  document.removeEventListener('visibilitychange', onStudyVisibilityChange)
  document.removeEventListener('selectionchange', scheduleSelectionNoteButton)
  window.removeEventListener('touchend', scheduleSelectionNoteButton)
  window.removeEventListener('scroll', scheduleSelectionNoteButton, true)
  window.removeEventListener('scroll', scheduleProgressSave)
  window.removeEventListener('pagehide', flushStudyTimeOnUnload)
  window.removeEventListener('pagehide', flushProgressOnUnload)
  window.removeEventListener('wheel', cancelRestoreOnUserMove)
  window.removeEventListener('touchstart', cancelRestoreOnUserMove)
  window.removeEventListener('pointerdown', cancelRestoreOnUserMove)
  window.removeEventListener('keydown', cancelRestoreOnUserMove)
  for (const eventName of STUDY_ACTIVITY_EVENTS) {
    window.removeEventListener(eventName, markStudyActivity)
  }
  if (studyTimer) window.clearInterval(studyTimer)
  window.clearTimeout(selectionButtonTimer)
  for (const timer of restoreTimers) window.clearTimeout(timer)
  restoreTimers = []
  void flushStudyTime()
  void flushProgress()
  document.body.classList.remove('drawer-open')
})
</script>

<template>
  <div class="doc-page" :class="{ 'focus-mode': focusMode }">
    <el-skeleton v-if="loading" :rows="12" animated class="page-loading doc-loading" />

    <template v-else-if="detail">
      <div class="doc-mobile-bar">
        <button class="doc-mobile-btn" type="button" @click="openMobilePanel('outline')">
          目录
        </button>
        <div class="doc-mobile-bar-right">
          <button
            class="doc-mobile-btn"
            type="button"
            @click="openMobilePanel('side', 'highlights')"
          >
            速记点
          </button>
          <button
            class="doc-mobile-btn"
            type="button"
            @click="openMobilePanel('side', 'notes')"
          >
            用户笔记<span v-if="notes.length" class="side-tab-count">{{ notes.length }}</span>
          </button>
        </div>
      </div>

      <aside
        ref="outlineRef"
        class="doc-outline"
        :class="{ 'mobile-open': mobilePanel === 'outline' }"
      >
        <div class="aside-sticky">
          <div class="aside-head">
            <div class="aside-title">目录</div>
            <button
              class="drawer-close"
              type="button"
              aria-label="关闭目录"
              @click="closeMobilePanel"
            >
              ×
            </button>
          </div>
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
              <span v-if="isQuizSection(sec)" class="outline-quiz-tag">练习</span>
            </a>
          </nav>
        </div>
      </aside>

      <article
        ref="articleRef"
        class="doc-article"
        :style="{ '--doc-font-size': `${fontSize}px`, '--doc-line-height': String(lineHeight) }"
        @contextmenu="onArticleContextMenu"
        @click="onArticleClick"
      >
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
            <span v-if="notes.length" class="meta-text">{{ notes.length }} 条笔记</span>
            <span v-if="readingMinutes" class="meta-text">约 {{ readingMinutes }} 分钟读完</span>
            <div class="doc-tools">
              <el-popover trigger="click" placement="bottom-end" :width="270">
                <template #reference>
                  <button type="button" class="doc-tool-btn">
                    <el-icon><Setting /></el-icon>
                    阅读设置
                  </button>
                </template>
                <div class="reading-prefs">
                  <div class="reading-row">
                    <span class="reading-label">正文字号</span>
                    <div class="reading-options">
                      <button
                        v-for="size in FONT_SIZES"
                        :key="size"
                        type="button"
                        class="reading-option"
                        :class="{ active: fontSize === size }"
                        @click="fontSize = size"
                      >
                        {{ size }}
                      </button>
                    </div>
                  </div>
                  <div class="reading-row">
                    <span class="reading-label">行距</span>
                    <div class="reading-options">
                      <button
                        v-for="(lh, index) in LINE_HEIGHTS"
                        :key="lh"
                        type="button"
                        class="reading-option"
                        :class="{ active: lineHeight === lh }"
                        @click="lineHeight = lh"
                      >
                        {{ index === 0 ? '紧凑' : index === 1 ? '标准' : '宽松' }}
                      </button>
                    </div>
                  </div>
                  <div class="reading-reset">
                    <el-button text size="small" @click="resetReadingPrefs">恢复默认</el-button>
                  </div>
                </div>
              </el-popover>
              <button
                type="button"
                class="doc-tool-btn doc-tool-focus"
                :class="{ active: focusMode }"
                @click="toggleFocusMode"
              >
                <el-icon><FullScreen /></el-icon>
                {{ focusMode ? '退出专注' : '专注模式' }}
              </button>
            </div>
          </div>
        </header>

        <div v-if="loggedIn" class="study-bar">
          <span class="study-bar-item">
            <span class="study-bar-label">本次学习</span>
            <strong>{{ formatStudyClock(studySession) }}</strong>
          </span>
          <span class="study-bar-item">
            <span class="study-bar-label">今日学习</span>
            <strong>{{ formatStudyDuration(studyTodaySeconds) }}</strong>
          </span>
          <span class="study-bar-item">
            <span class="study-bar-label">本篇累计</span>
            <strong>{{ formatStudyDuration(studyDocSeconds) }}</strong>
          </span>
        </div>

        <div v-if="detail.intro_md" class="doc-intro" data-note-scope="intro">
          <MarkdownView :source="detail.intro_md" />
        </div>

        <section
          v-for="sec in detail.sections"
          :id="`sec-${sec.id}`"
          :key="sec.id"
          class="doc-section"
          :data-note-scope="isQuizSection(sec) && !showQuizRaw(sec.id) ? undefined : String(sec.id)"
        >
          <component :is="`h${Math.min(Math.max(sec.level, 2), 4)}`" class="section-heading">
            {{ sec.title }}
          </component>
          <template v-if="isQuizSection(sec) && !loggedIn">
            <div class="quiz-toolbar">
              <span class="quiz-toolbar-hint">游客模式：登录后可在线作答，自动判分并收录错题</span>
              <router-link
                class="quiz-raw-toggle"
                :to="{ path: '/login', query: { redirect: route.fullPath } }"
              >
                去登录
              </router-link>
            </div>
            <MarkdownView :source="sec.content_md" />
          </template>
          <template v-else-if="isQuizSection(sec) && !showQuizRaw(sec.id)">
            <div class="quiz-toolbar">
              <span class="quiz-toolbar-hint">在线作答 · 提交后立即判分，答错自动收入错题本</span>
              <button type="button" class="quiz-raw-toggle" @click="toggleQuizRaw(sec.id)">
                查看原文
              </button>
            </div>
            <QuizPanel :section-id="sec.id" />
          </template>
          <template v-else-if="isQuizSection(sec)">
            <div class="quiz-toolbar">
              <span class="quiz-toolbar-hint">原文模式</span>
              <button type="button" class="quiz-raw-toggle" @click="toggleQuizRaw(sec.id)">
                返回练习
              </button>
            </div>
            <MarkdownView :source="sec.content_md" />
          </template>
          <MarkdownView
            v-else-if="sec.content_md && sec.content_md.trim()"
            :source="sec.content_md"
          />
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

      <aside
        ref="highlightsAsideRef"
        class="doc-highlights"
        :class="{ 'mobile-open': mobilePanel === 'side' }"
      >
        <div class="aside-sticky">
          <div class="aside-head aside-head-mobile">
            <div class="aside-title">速记 / 笔记</div>
            <button
              class="drawer-close"
              type="button"
              aria-label="关闭速记与笔记"
              @click="closeMobilePanel"
            >
              ×
            </button>
          </div>
          <div class="side-tabs">
            <button
              class="side-tab"
              :class="{ active: sideTab === 'highlights' }"
              @click="switchSideTab('highlights')"
            >
              速记点
            </button>
            <button
              class="side-tab"
              :class="{ active: sideTab === 'notes' }"
              @click="switchSideTab('notes')"
            >
              用户笔记<span v-if="notes.length" class="side-tab-count">{{ notes.length }}</span>
            </button>
          </div>

          <template v-if="sideTab === 'highlights'">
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
          </template>

          <template v-else>
            <div v-if="!notes.length" class="note-hint">
              <template v-if="!loggedIn">
                登录后可给正文添加颜色标记与笔记。
                <router-link
                  class="note-hint-link"
                  :to="{ path: '/login', query: { redirect: route.fullPath } }"
                >
                  去登录
                </router-link>
              </template>
              <template v-else-if="touchMode">
                选中正文文字后点击「记笔记」，即可标记颜色并添加笔记
              </template>
              <template v-else>选中正文文字后右击，可标记颜色并添加笔记</template>
            </div>
            <div v-if="notes.length" class="note-cats">
              <button
                v-for="cat in availableNoteCategories"
                :key="cat"
                class="hl-tab"
                :class="{ active: activeNoteCategory === cat }"
                @click="activeNoteCategory = cat"
              >
                {{ cat }}
              </button>
            </div>
            <div ref="noteListRef" class="note-list">
              <div
                v-for="note in filteredNotes"
                :key="note.id"
                class="note-card"
                :class="[`note-card-${note.color}`, { active: activeNoteId === note.id }]"
                :data-note-card="note.id"
              >
                <div class="note-card-head">
                  <span class="note-cat-badge" :class="`note-cat-${categoryClass(note.category)}`">
                    {{ note.category }}
                  </span>
                  <button class="note-quote" @click="jumpToNote(note)">
                    {{ note.quote }}
                  </button>
                </div>

                <template v-if="editingNoteId === note.id">
                  <div class="note-edit-cats">
                    <button
                      v-for="cat in NOTE_CATEGORIES"
                      :key="cat"
                      class="note-cat-pill"
                      :class="{ active: editingNoteCategory === cat }"
                      type="button"
                      @click.stop="editingNoteCategory = cat"
                    >
                      <span class="note-cat-dot" :class="`note-dot-${categoryColor(cat)}`"></span>
                      {{ cat }}
                    </button>
                  </div>
                  <textarea
                    v-model="editingNoteText"
                    class="note-textarea"
                    rows="3"
                    :maxlength="MAX_NOTE_LEN"
                    placeholder="写下你的笔记..."
                    @click.stop
                  ></textarea>
                  <div class="note-edit-actions">
                    <button
                      class="note-btn primary"
                      type="button"
                      :disabled="noteBusyId === note.id"
                      @click.stop="saveEditNote(note)"
                    >
                      {{ noteBusyId === note.id ? '保存中...' : '保存' }}
                    </button>
                    <button class="note-btn" type="button" @click.stop="cancelEditNote">取消</button>
                  </div>
                </template>

                <template v-else>
                  <p v-if="note.note" class="note-text">{{ note.note }}</p>
                  <p v-else class="note-text note-text-empty">仅标注了分类，点击编辑可补充笔记</p>
                  <div class="note-actions" @click.stop>
                    <span class="note-actions-color">
                      <span class="note-cat-dot" :class="`note-dot-${note.color}`"></span>
                      {{ note.category }} · {{ COLOR_LABELS[note.color] || '黄色' }}
                    </span>
                    <div class="note-btns">
                      <button
                        class="note-link-btn"
                        type="button"
                        @click.stop="startEditNote(note)"
                      >
                        编辑
                      </button>
                      <button
                        class="note-link-btn danger"
                        type="button"
                        @click.stop="removeNote(note)"
                      >
                        删除
                      </button>
                    </div>
                  </div>
                </template>
              </div>
              <el-empty v-if="!notes.length" description="暂无笔记" :image-size="56" />
            </div>
          </template>
        </div>
      </aside>

      <div
        v-if="mobilePanel"
        class="doc-mobile-mask"
        aria-hidden="true"
        @click="closeMobilePanel"
      ></div>
    </template>

    <Teleport to="body">
      <button
        v-if="selectionNoteBtn.visible"
        class="note-selection-btn"
        type="button"
        :style="{ left: `${selectionNoteBtn.x}px`, top: `${selectionNoteBtn.y}px` }"
        @click="openNoteMenuFromTouchSelection"
      >
        记笔记
      </button>
    </Teleport>

    <Teleport to="body">
      <div
        v-if="menuOpen"
        ref="noteMenuRef"
        class="note-menu"
        :style="{ left: `${menuX}px`, top: `${menuY}px` }"
      >
        <div class="note-menu-quote">{{ menuQuote }}</div>
        <div class="note-menu-field">
          <div class="note-menu-label">笔记内容</div>
          <textarea
            ref="noteMenuInputRef"
            v-model="menuText"
            class="note-textarea note-menu-input"
            rows="4"
            :maxlength="MAX_NOTE_LEN"
            placeholder="写点笔记（可选）..."
          ></textarea>
        </div>
        <div class="note-menu-cats">
          <span class="note-menu-cats-label">分类</span>
          <button
            v-for="cat in NOTE_CATEGORIES"
            :key="cat"
            class="note-cat-pill"
            :class="{ active: menuCategory === cat }"
            type="button"
            @click="menuCategory = cat"
          >
            <span class="note-cat-dot" :class="`note-dot-${categoryColor(cat)}`"></span>
            {{ cat }}
          </button>
        </div>
        <div class="note-menu-foot">
          <div class="note-menu-legend">
            <span class="note-cat-dot" :class="`note-dot-${menuCategoryColor}`"></span>
            <span>{{ menuCategory }} · {{ menuCategoryColorLabel }}标记</span>
          </div>
          <div class="note-menu-actions">
            <button class="note-btn" type="button" @click="closeNoteMenu">取消</button>
            <button
              class="note-btn primary"
              type="button"
              :disabled="menuSaving"
              @click="saveNoteFromMenu"
            >
              {{ menuSaving ? '保存中...' : '保存笔记' }}
            </button>
          </div>
        </div>
      </div>
    </Teleport>
  </div>
</template>
