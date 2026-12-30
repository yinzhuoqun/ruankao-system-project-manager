export interface UserOut {
  id: number
  username: string
  email: string | null
  goal: string
  is_admin: boolean
  created_at: string
}

export interface GoalSuggestionsOut {
  items: string[]
  source: 'ai' | 'fallback'
}

export interface QaSuggestionsOut {
  hour: string
  items: string[]
  source: 'ai' | 'fallback'
}

export interface TokenResponse {
  access_token: string
  token_type: string
  user: UserOut
}

export interface ChapterCard {
  id: number
  code: string
  title: string
  importance: number
  day_from: number | null
  day_to: number | null
  document_count: number
  section_count: number
  document_id?: number | null
  document_title?: string | null
}

export interface PartGroup {
  name: string
  chapters: ChapterCard[]
}

export interface ChaptersResponse {
  parts: PartGroup[]
}

export interface DocumentSummary {
  id: number
  title: string
  category: string
  day: number | null
  chapter_id: number | null
  chapter_code: string | null
  chapter_title: string | null
  section_count: number
  char_count: number
}

export interface ChapterDetail {
  chapter: ChapterCard
  part: string
  summary_md: string | null
  documents: DocumentSummary[]
}

export interface SectionOut {
  id: number
  parent_id: number | null
  level: number
  title: string
  content_md: string
}

export interface HighlightOut {
  id: number
  type: string
  content: string
  section_id: number
  document_id: number
  chapter_id: number | null
  breadcrumb?: string | null
  document_title?: string | null
}

export interface DocumentProgressOut {
  document_id: number
  section_id: number | null
  section_ratio: number
  document_ratio: number
  updated_at: string | null
}

export interface DocumentProgressIn {
  section_id: number | null
  section_ratio: number
  document_ratio: number
}

export interface DocumentDetail {
  document: DocumentSummary
  intro_md: string | null
  sections: SectionOut[]
  highlights: HighlightOut[]
  prev_document: DocumentSummary | null
  next_document: DocumentSummary | null
}

export interface SearchResult {
  chunk_id: number
  section_id: number
  document_id: number
  document_title: string
  chapter_code: string | null
  chapter_title: string | null
  breadcrumb: string
  snippet: string
  score: number
}

export interface SearchResponse {
  query: string
  mode: string
  total: number
  results: SearchResult[]
}

export interface HighlightsResponse {
  total: number
  items: HighlightOut[]
}

export type NoteColor = 'yellow' | 'orange' | 'red' | 'gray' | 'green' | 'blue' | 'pink' | 'purple'
export type NoteCategory = '考点' | '必备' | '易错' | '疑问' | '待复习' | '其他'

export interface UserNoteOut {
  id: number
  document_id: number
  section_id: number | null
  start_offset: number
  end_offset: number
  quote: string
  note: string
  color: NoteColor
  category: NoteCategory
  created_at: string
  updated_at: string
}

export interface UserNoteCreatePayload {
  section_id: number | null
  start_offset: number
  end_offset: number
  quote: string
  note: string
  category: NoteCategory
}

export interface StudySummaryOut {
  today_seconds: number
  document_today_seconds: number
  document_seconds: number
  total_seconds: number
}

export interface StudyLeaderboardItem {
  rank: number
  user_id: number
  username: string
  goal: string
  seconds: number
  study_days: number
  document_count: number
  note_count: number
  is_me: boolean
}

export interface StudyLeaderboardOut {
  period: 'today' | 'week' | 'month' | 'all'
  participant_count: number
  items: StudyLeaderboardItem[]
  my_seconds: number
  my_rank: number | null
  my_study_days: number
  my_document_count: number
  my_streak_days: number
  my_note_count: number
  my_goal: string
}

export interface MetaResponse {
  chapter_count: number
  document_count: number
  section_count: number
  chunk_count: number
  highlight_count: number
  embedded_chunk_count: number
  embedding_model: string
  llm_ready: boolean
  llm_model: string
}

export interface Citation {
  index: number
  chunk_id: number
  section_id: number
  document_id: number
  document_title: string
  chapter_code: string | null
  chapter_title: string | null
  breadcrumb: string
  snippet: string
}

export interface ConversationOut {
  id: number
  title: string
  chapter_id: number | null
  created_at: string
  updated_at: string
}

export interface MessageOut {
  id: number
  role: string
  content: string
  citations: Citation[] | null
  created_at: string
}

export interface ConversationDetail {
  conversation: ConversationOut
  messages: MessageOut[]
}

export interface AdminUserOut {
  id: number
  username: string
  email: string | null
  goal: string
  created_at: string
  last_seen_at: string | null
  is_admin: boolean
  login_disabled: boolean
  ai_disabled: boolean
  ai_call_count: number
  ai_scene_counts: Record<string, number>
  last_ai_at: string | null
  conversation_count: number
  message_count: number
}

export interface AdminUserUpdate {
  is_admin?: boolean
  login_disabled?: boolean
  ai_disabled?: boolean
}

export interface AiUsageLogOut {
  id: number
  user_id: number
  username: string
  scene: string
  model: string | null
  detail: string
  created_at: string
}
