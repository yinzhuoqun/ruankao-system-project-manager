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
  progress_ratio: number
  completed: boolean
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

export type HighlightMarkStatus = 'known' | 'unclear'

export interface HighlightMarkOut {
  highlight_id: number
  status: HighlightMarkStatus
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
  truncated: boolean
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

export interface UserNoteListItem extends UserNoteOut {
  document_title: string
  day: number | null
  chapter_code: string | null
  chapter_title: string | null
  section_title: string | null
}

export interface StudySummaryOut {
  today_seconds: number
  document_today_seconds: number
  document_seconds: number
  total_seconds: number
}

export interface StudyHomeDocument {
  document_id: number
  title: string
  day: number | null
  chapter_code: string | null
  chapter_title: string | null
  section_id: number | null
  document_ratio: number
  updated_at: string | null
}

export interface StudyHomeOut {
  continue_document: StudyHomeDocument | null
  learning_document_count: number
  started_document_count: number
  completed_document_count: number
  today_seconds: number
  total_seconds: number
  streak_days: number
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
  streak_days: number
  completed_document_count: number
  quiz_answered: number
  quiz_correct: number
  quiz_accuracy: number
  is_me: boolean
}

export interface StudyLeaderboardOut {
  period: 'today' | 'week' | 'month' | 'all'
  metric: 'time' | 'streak' | 'documents' | 'quiz'
  participant_count: number
  items: StudyLeaderboardItem[]
  my_seconds: number
  my_rank: number | null
  my_study_days: number
  my_document_count: number
  my_streak_days: number
  my_note_count: number
  my_completed_document_count: number
  my_quiz_answered: number
  my_quiz_correct: number
  my_quiz_accuracy: number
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

export interface QuizOption {
  key: string
  text: string
}

export interface QuizQuestion {
  uid: string
  section_id: number | null
  number: number
  stem: string
  options: QuizOption[]
  answer: string
  analysis: string
  my_answer: string | null
  my_correct: boolean | null
}

export interface QuizSectionOut {
  section_id: number
  document_id: number
  document_title: string
  title: string
  questions: QuizQuestion[]
}

export interface QuizAnswerOut {
  uid: string
  correct: boolean
  answer: string
  analysis: string
  my_answer: string
  my_correct: boolean
}

export interface WrongQuestionGroup {
  document_id: number
  document_title: string
  day: number | null
  chapter_code: string | null
  chapter_title: string | null
  questions: QuizQuestion[]
}

export interface WrongBookOut {
  total: number
  groups: WrongQuestionGroup[]
}

export interface MockQuestion {
  uid: string
  section_id: number
  number: number
  stem: string
  options: QuizOption[]
  document_title: string
  chapter_code: string | null
  chapter_title: string | null
  source: 'digest' | 'ai'
}

export interface MockStartOut {
  questions: MockQuestion[]
  duration_seconds: number
}

export interface MockResultQuestion extends MockQuestion {
  answer: string
  analysis: string
  selected: string | null
  correct: boolean
}

export interface MockSubmitOut {
  total: number
  correct_count: number
  score: number
  duration_seconds: number
  questions: MockResultQuestion[]
}

export interface MockGenerateOut {
  created: number
  skipped: number
}

export interface MockStatsOut {
  digest: number
  ai: number
  total: number
}

export interface CaseQuestion {
  number: number
  text: string
}

export interface CasePoint {
  index: number
  question_number: number
  text: string
}

export interface CaseItem {
  uid: string
  section_id: number
  document_id: number
  document_title: string
  day: number | null
  chapter_code: string | null
  chapter_title: string | null
  title: string
  background: string
  questions: CaseQuestion[]
  points: CasePoint[]
}

export interface CaseCheck {
  case_uid: string
  point_index: number
}
