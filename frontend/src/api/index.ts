import { http } from './http'
import type {
  AdminUserOut,
  AdminUserUpdate,
  AiUsageLogOut,
  ChapterDetail,
  ChaptersResponse,
  ConversationDetail,
  ConversationOut,
  DocumentDetail,
  DocumentProgressIn,
  DocumentProgressOut,
  DocumentSummary,
  GoalSuggestionsOut,
  HighlightsResponse,
  MetaResponse,
  NoteCategory,
  QaSuggestionsOut,
  SearchResponse,
  StudyLeaderboardOut,
  StudySummaryOut,
  TokenResponse,
  UserNoteCreatePayload,
  UserNoteOut,
  UserOut,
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

export async function fetchStudyLeaderboard(params?: {
  period?: 'today' | 'week' | 'month' | 'all'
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
  limit?: number
  offset?: number
}): Promise<HighlightsResponse> {
  const { data } = await http.get<HighlightsResponse>('/highlights', { params })
  return data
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

export async function fetchAdminAiUsage(
  userId: number,
  limit = 50,
): Promise<AiUsageLogOut[]> {
  const { data } = await http.get<AiUsageLogOut[]>('/admin/ai-usage', {
    params: { user_id: userId, limit },
  })
  return data
}
