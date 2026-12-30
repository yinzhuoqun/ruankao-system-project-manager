import { http } from './http'
import type {
  AdminUserOut,
  AdminUserUpdate,
  AiUsageLogOut,
  CaseCheck,
  CaseItem,
  ChapterDetail,
  ChaptersResponse,
  ConversationDetail,
  ConversationOut,
  DocumentDetail,
  DocumentProgressIn,
  DocumentProgressOut,
  DocumentSummary,
  GoalSuggestionsOut,
  HighlightMarkOut,
  HighlightMarkStatus,
  HighlightsResponse,
  MetaResponse,
  MockGenerateOut,
  MockStartOut,
  MockStatsOut,
  MockSubmitOut,
  NoteCategory,
  QaSuggestionsOut,
  QuizAnswerOut,
  QuizSectionOut,
  SearchResponse,
  StudyHomeOut,
  StudyLeaderboardOut,
  StudySummaryOut,
  TokenResponse,
  UserNoteCreatePayload,
  UserNoteListItem,
  UserNoteOut,
  UserOut,
  WrongBookOut,
} from '@/types'

export async function login(username: string, password: string): Promise<TokenResponse> {
  const { data } = await http.post<TokenResponse>('/auth/login', { username, password })
  return data
}

export async function register(
  username: string,
  email: string,
  code: string,
  password: string,
): Promise<TokenResponse> {
  const { data } = await http.post<TokenResponse>('/auth/register', {
    username,
    email,
    code,
    password,
  })
  return data
}

export async function sendEmailCode(
  email: string,
  purpose: 'register' | 'bind_email' | 'reset_password',
): Promise<{ ok: boolean; cooldown_seconds: number }> {
  const { data } = await http.post<{ ok: boolean; cooldown_seconds: number }>(
    '/auth/email-code',
    { email, purpose },
  )
  return data
}

export async function resetPassword(
  email: string,
  code: string,
  newPassword: string,
): Promise<void> {
  await http.post('/auth/reset-password', { email, code, new_password: newPassword })
}

export async function fetchMe(): Promise<UserOut> {
  const { data } = await http.get<UserOut>('/auth/me')
  return data
}

export async function changePassword(oldPassword: string, newPassword: string): Promise<void> {
  await http.post('/auth/change-password', {
    old_password: oldPassword,
    new_password: newPassword,
  })
}

export async function bindEmail(email: string, code: string): Promise<UserOut> {
  const { data } = await http.post<UserOut>('/auth/email', { email, code })
  return data
}

export async function saveStudyGoal(goal: string): Promise<UserOut> {
  const { data } = await http.post<UserOut>('/auth/goal', { goal })
  return data
}

export async function fetchGoalSuggestions(): Promise<GoalSuggestionsOut> {
  const { data } = await http.post<GoalSuggestionsOut>('/auth/goal/suggestions')
  return data
}

export async function fetchChapters(): Promise<ChaptersResponse> {
  const { data } = await http.get<ChaptersResponse>('/chapters')
  return data
}

export async function fetchChapter(code: string): Promise<ChapterDetail> {
  const { data } = await http.get<ChapterDetail>(`/chapters/${encodeURIComponent(code)}`)
  return data
}

export async function fetchDocuments(category?: string): Promise<DocumentSummary[]> {
  const { data } = await http.get<DocumentSummary[]>('/documents', {
    params: category ? { category } : undefined,
  })
  return data
}

export async function fetchDocument(id: number | string): Promise<DocumentDetail> {
  const { data } = await http.get<DocumentDetail>(`/documents/${id}`)
  return data
}

export async function searchKnowledge(params: {
  q: string
  mode?: string
  chapter?: string
  limit?: number
}): Promise<SearchResponse> {
  const { data } = await http.get<SearchResponse>('/search', { params })
  return data
}

export async function fetchDocumentProgress(
  documentId: number | string,
): Promise<DocumentProgressOut> {
  const { data } = await http.get<DocumentProgressOut>(`/documents/${documentId}/progress`)
  return data
}

export async function saveDocumentProgress(
  documentId: number,
  payload: DocumentProgressIn,
): Promise<DocumentProgressOut> {
  const { data } = await http.put<DocumentProgressOut>(
    `/documents/${documentId}/progress`,
    payload,
  )
  return data
}

export async function fetchDocumentNotes(documentId: number | string): Promise<UserNoteOut[]> {
  const { data } = await http.get<UserNoteOut[]>(`/documents/${documentId}/notes`)
  return data
}

export async function createDocumentNote(
  documentId: number | string,
  payload: UserNoteCreatePayload,
): Promise<UserNoteOut> {
  const { data } = await http.post<UserNoteOut>(`/documents/${documentId}/notes`, payload)
  return data
}

export async function updateNote(
  noteId: number,
  payload: { note?: string; category?: NoteCategory },
): Promise<UserNoteOut> {
  const { data } = await http.patch<UserNoteOut>(`/notes/${noteId}`, payload)
  return data
}

export async function deleteNote(noteId: number): Promise<void> {
  await http.delete(`/notes/${noteId}`)
}

export async function fetchMyNotes(): Promise<UserNoteListItem[]> {
  const { data } = await http.get<UserNoteListItem[]>('/notes')
  return data
}

export async function fetchStudySummary(documentId: number | string): Promise<StudySummaryOut> {
  const { data } = await http.get<StudySummaryOut>('/study/summary', {
    params: { document_id: documentId },
  })
  return data
}

export async function reportStudyTime(
  documentId: number,
  seconds: number,
): Promise<StudySummaryOut> {
  const { data } = await http.post<StudySummaryOut>('/study/heartbeat', {
    document_id: documentId,
    seconds,
  })
  return data
}

export async function fetchStudyHome(): Promise<StudyHomeOut> {
  const { data } = await http.get<StudyHomeOut>('/study/home')
  return data
}

export async function fetchStudyLeaderboard(params?: {
  period?: 'today' | 'week' | 'month' | 'all'
  metric?: 'time' | 'streak' | 'documents' | 'quiz'
  limit?: number
}): Promise<StudyLeaderboardOut> {
  const { data } = await http.get<StudyLeaderboardOut>('/study/leaderboard', { params })
  return data
}

export async function fetchQaSuggestions(): Promise<QaSuggestionsOut> {
  const { data } = await http.get<QaSuggestionsOut>('/qa/suggestions')
  return data
}

export async function fetchHighlights(params: {
  type?: string
  chapter?: string
  mark_status?: HighlightMarkStatus
  limit?: number
  offset?: number
}): Promise<HighlightsResponse> {
  const { data } = await http.get<HighlightsResponse>('/highlights', { params })
  return data
}

export async function fetchHighlightMarks(): Promise<HighlightMarkOut[]> {
  const { data } = await http.get<HighlightMarkOut[]>('/highlights/marks')
  return data
}

export async function setHighlightMark(
  highlightId: number,
  status: HighlightMarkStatus,
): Promise<HighlightMarkOut> {
  const { data } = await http.put<HighlightMarkOut>(`/highlights/${highlightId}/mark`, {
    status,
  })
  return data
}

export async function clearHighlightMark(highlightId: number): Promise<void> {
  await http.delete(`/highlights/${highlightId}/mark`)
}

export async function fetchMeta(): Promise<MetaResponse> {
  const { data } = await http.get<MetaResponse>('/meta')
  return data
}

export async function fetchConversations(): Promise<ConversationOut[]> {
  const { data } = await http.get<ConversationOut[]>('/conversations')
  return data
}

export async function fetchConversation(id: number): Promise<ConversationDetail> {
  const { data } = await http.get<ConversationDetail>(`/conversations/${id}`)
  return data
}

export async function deleteConversation(id: number): Promise<void> {
  await http.delete(`/conversations/${id}`)
}

export async function fetchAdminUsers(): Promise<AdminUserOut[]> {
  const { data } = await http.get<AdminUserOut[]>('/admin/users')
  return data
}

export async function updateAdminUser(
  userId: number,
  payload: AdminUserUpdate,
): Promise<AdminUserOut> {
  const { data } = await http.patch<AdminUserOut>(`/admin/users/${userId}`, payload)
  return data
}

export async function fetchQuizSection(sectionId: number): Promise<QuizSectionOut> {
  const { data } = await http.get<QuizSectionOut>(`/quiz/section/${sectionId}`)
  return data
}

export async function submitQuizAnswer(payload: {
  section_id: number
  number: number
  selected: string
}): Promise<QuizAnswerOut> {
  const { data } = await http.post<QuizAnswerOut>('/quiz/answer', payload)
  return data
}

export async function fetchWrongBook(): Promise<WrongBookOut> {
  const { data } = await http.get<WrongBookOut>('/quiz/wrong-book')
  return data
}

export async function removeWrongQuestion(questionUid: string): Promise<void> {
  await http.delete(`/quiz/wrong-book/${questionUid}`)
}

export async function startMockExam(payload: {
  count: number
  chapter_code?: string
}): Promise<MockStartOut> {
  const { data } = await http.post<MockStartOut>('/quiz/mock/start', payload)
  return data
}

export async function submitMockExam(payload: {
  answers: Array<{ uid: string; selected: string | null }>
  duration_seconds: number
}): Promise<MockSubmitOut> {
  const { data } = await http.post<MockSubmitOut>('/quiz/mock/submit', payload)
  return data
}

export async function generateMockQuestions(payload: {
  chapter_code?: string
}): Promise<MockGenerateOut> {
  const { data } = await http.post<MockGenerateOut>('/quiz/questions/generate', payload, {
    timeout: 180000,
  })
  return data
}

export async function fetchMockStats(chapterCode?: string): Promise<MockStatsOut> {
  const { data } = await http.get<MockStatsOut>('/quiz/questions/stats', {
    params: { chapter_code: chapterCode || undefined },
  })
  return data
}

export async function fetchCases(): Promise<CaseItem[]> {
  const { data } = await http.get<CaseItem[]>('/cases')
  return data
}

export async function fetchCaseChecks(): Promise<CaseCheck[]> {
  const { data } = await http.get<CaseCheck[]>('/cases/checks')
  return data
}

export async function setCaseCheck(
  caseUid: string,
  pointIndex: number,
  checked: boolean,
): Promise<void> {
  await http.put(`/cases/${caseUid}/checks`, { point_index: pointIndex, checked })
}

export async function fetchAdminAiUsage(
  userId: number,
  limit = 50,
): Promise<AiUsageLogOut[]> {
  const { data } = await http.get<AiUsageLogOut[]>('/admin/ai-usage', {
    params: { user_id: userId, limit },
  })
  return data
}
