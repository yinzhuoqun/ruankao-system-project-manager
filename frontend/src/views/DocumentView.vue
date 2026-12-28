<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'

import {
  createDocumentNote,
  deleteNote,
  fetchDocument,
  fetchDocumentNotes,
  fetchStudySummary,
  reportStudyTime,
  updateNote,
} from '@/api'
import { apiErrorMessage } from '@/api/http'
import MarkdownView from '@/components/MarkdownView.vue'
import type {
  DocumentDetail,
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

const HIGHLIGHT_TYPES = ['口诀', '考点', '易错', '辨析', '公式']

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
const NOTE_COLORS: Array<{ key: NoteColor; label: string }> = [
  { key: 'yellow', label: '黄色' },
  { key: 'green', label: '绿色' },
  { key: 'blue', label: '蓝色' },
  { key: 'pink', label: '粉色' },
  { key: 'purple', label: '紫色' },
]
const NOTE_CATEGORIES: NoteCategory[] = ['重点', '易错', '疑问', '待复习', '其他']

const notes = ref<UserNoteOut[]>([])
const sideTab = ref<'highlights' | 'notes'>('highlights')
const activeNoteId = ref<number | null>(null)
const editingNoteId = ref<number | null>(null)
const editingNoteText = ref('')
const editingNoteCategory = ref<NoteCategory>('重点')
const activeNoteCategory = ref<'全部' | NoteCategory>('全部')
const noteBusyId = ref<number | null>(null)

const menuOpen = ref(false)
const menuX = ref(0)
const menuY = ref(0)
const menuColor = ref<NoteColor>('yellow')
const menuCategory = ref<NoteCategory>('重点')
const menuText = ref('')
const menuQuote = ref('')
const menuSaving = ref(false)
let pendingSelection: PendingSelection | null = null

/* ---------- 学习时长统计（学习排行榜数据来源） ---------- */

const STUDY_FLUSH_SECONDS = 15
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
  if (studyPending.value >= STUDY_FLUSH_SECONDS) void flushStudyTime()
}

function flushStudyTime(): Promise<void> {
  const docId = studyDocId
  const seconds = studyPending.value
  if (docId == null || seconds <= 0) return Promise.resolve()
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

function colorLabel(color: NoteColor) {
  return NOTE_COLORS.find((item) => item.key === color)?.label || '黄色'
}

function lastNoteColor(): NoteColor {
  try {
    const saved = localStorage.getItem('rk_note_color') as NoteColor | null
    if (saved && NOTE_COLORS.some((item) => item.key === saved)) return saved
  } catch {
    // 忽略本地存储不可用
  }
  return 'yellow'
}

function rememberNoteColor(color: NoteColor) {
  try {
    localStorage.setItem('rk_note_color', color)
  } catch {
    // 忽略本地存储不可用
  }
}

function lastNoteCategory(): NoteCategory {
  try {
    const saved = localStorage.getItem('rk_note_category') as NoteCategory | null
    if (saved && NOTE_CATEGORIES.includes(saved)) return saved
  } catch {
    // 忽略本地存储不可用
  }
  return '重点'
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
    重点: 'exam',
    易错: 'pitfall',
    疑问: 'compare',
    待复习: 'mnemonic',
    其他: 'note',
  }
  return map[category] || 'note'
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
  const container = scopeEl.querySelector<HTMLElement>('.markdown-body')
  if (!container || !container.contains(node)) return null
  const raw = scopeEl.dataset.noteScope
  const sectionId = raw && raw !== 'intro' ? Number(raw) : null
  return { container, sectionId: sectionId != null && !Number.isNaN(sectionId) ? sectionId : null }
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
    const container = scopeEl.querySelector<HTMLElement>('.markdown-body')
    if (!container) return
    const raw = scopeEl.dataset.noteScope
    const sectionId = raw && raw !== 'intro' ? Number(raw) : null
    const scopeNotes = notes.value.filter((note) => note.section_id === sectionId)
    applyNoteMarks(container, scopeNotes)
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

async function openNoteMenu(pending: PendingSelection, x: number, y: number) {
  pendingSelection = pending
  menuQuote.value = pending.quote
  menuText.value = ''
  menuColor.value = lastNoteColor()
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

function openNoteMenuForRect(pending: PendingSelection, rect: DOMRect) {
  // 优先显示在选区下方，底部空间不足时显示在上方
  const estimatedHeight = 320
  const below = rect.bottom + 10
  const y =
    below + estimatedHeight > window.innerHeight
      ? Math.max(12, rect.top - estimatedHeight - 10)
      : below
  void openNoteMenu(pending, rect.left, y)
}

function onArticleMouseUp(event: MouseEvent) {
  if (event.button !== 0 || menuOpen.value) return
  const result = extractSelectionPayload()
  if (result.status === 'ok') {
    openNoteMenuForRect(result.pending, result.rect)
  } else if (result.status === 'too-long') {
    ElMessage.warning(`单条笔记最多选择 ${MAX_QUOTE_LEN} 字`)
  }
}

function onArticleContextMenu(event: MouseEvent) {
  if (menuOpen.value) {
    // 笔记编辑框已打开时，拦截浏览器原生右键菜单，避免打断输入
    event.preventDefault()
    return
  }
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

function onWindowResize() {
  if (!isNarrowScreen() && mobilePanel.value) closeMobilePanel()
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
      color: menuColor.value,
      category: menuCategory.value,
    })
    rememberNoteColor(created.color)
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
  editingNoteCategory.value = '重点'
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
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '保存笔记失败'))
  } finally {
    noteBusyId.value = null
  }
}

async function changeNoteColor(note: UserNoteOut, color: NoteColor) {
  if (note.color === color || noteBusyId.value != null) return
  noteBusyId.value = note.id
  try {
    const updated = await updateNote(note.id, { color })
    replaceNote(updated)
    await refreshNoteMarks()
  } catch (error) {
    ElMessage.error(apiErrorMessage(error, '修改颜色失败'))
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
  studyDocId = null
  studyPending.value = 0
  studySession.value = 0
  studySummary.value = null
  detail.value = null
  notes.value = []
  closeNoteMenu()
  closeMobilePanel()
  activeNoteId.value = null
  cancelEditNote()
  activeType.value = '全部'
  activeNoteCategory.value = '全部'
  activeSectionId.value = null
  sideTab.value = 'highlights'
  try {
    const [docResult, notesResult, studyResult] = await Promise.allSettled([
      fetchDocument(String(route.params.id)),
      fetchDocumentNotes(String(route.params.id)),
      fetchStudySummary(String(route.params.id)),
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
    studySession.value = 0
    studyLastActivityAt = Date.now()
    sideTab.value = notes.value.length ? 'notes' : 'highlights'
    loading.value = false
    await nextTick()
    setupObserver()
    await scrollToHash(false)
    await refreshNoteMarks()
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
  document.addEventListener('pointerdown', onGlobalPointerDown)
  document.addEventListener('keydown', onGlobalKeydown)
  window.addEventListener('resize', onWindowResize)
  document.addEventListener('visibilitychange', onStudyVisibilityChange)
  window.addEventListener('pagehide', flushStudyTimeOnUnload)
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
  window.removeEventListener('pagehide', flushStudyTimeOnUnload)
  for (const eventName of STUDY_ACTIVITY_EVENTS) {
    window.removeEventListener(eventName, markStudyActivity)
  }
  if (studyTimer) window.clearInterval(studyTimer)
  void flushStudyTime()
  document.body.classList.remove('drawer-open')
})
</script>

<template>
  <div class="doc-page">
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
            </a>
          </nav>
        </div>
      </aside>

      <article
        ref="articleRef"
        class="doc-article"
        @mouseup="onArticleMouseUp"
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
          </div>
        </header>

        <div class="study-bar">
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
          :data-note-scope="String(sec.id)"
        >
          <component :is="`h${Math.min(Math.max(sec.level, 2), 4)}`" class="section-heading">
            {{ sec.title }}
          </component>
          <MarkdownView v-if="sec.content_md && sec.content_md.trim()" :source="sec.content_md" />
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
              选中正文文字，即可标记颜色并添加笔记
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
                  <span class="hl-badge note-cat-badge" :class="`hl-${categoryClass(note.category)}`">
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
                  <p v-else class="note-text note-text-empty">仅标注颜色，点击编辑可补充笔记</p>
                  <div class="note-actions" @click.stop>
                    <div class="note-colors">
                      <button
                        v-for="color in NOTE_COLORS"
                        :key="color.key"
                        class="note-color-btn"
                        :class="[`note-dot-${color.key}`, { active: note.color === color.key }]"
                        type="button"
                        :title="color.label"
                        :aria-label="`标记为${color.label}`"
                        @click.stop="changeNoteColor(note, color.key)"
                      ></button>
                    </div>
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
            {{ cat }}
          </button>
        </div>
        <div class="note-menu-foot">
          <div class="note-menu-colors">
            <button
              v-for="color in NOTE_COLORS"
              :key="color.key"
              class="note-color-btn"
              :class="[`note-dot-${color.key}`, { active: menuColor === color.key }]"
              type="button"
              :title="color.label"
              :aria-label="`标记为${color.label}`"
              @click="menuColor = color.key"
            ></button>
            <span class="note-menu-color-label">{{ colorLabel(menuColor) }}</span>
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
