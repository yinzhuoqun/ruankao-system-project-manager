import { http } from './http'
import type {
  ChapterDetail,
  ChaptersResponse,
  ConversationDetail,
  ConversationOut,
  DocumentDetail,
  DocumentSummary,
  HighlightsResponse,
  MetaResponse,
  SearchResponse,
  TokenResponse,
  UserOut,
} from '@/types'

export async function login(username: string, password: string): Promise<TokenResponse> {
  const { data } = await http.post<TokenResponse>('/auth/login', { username, password })
  return data
}

export async function register(username: string, password: string): Promise<TokenResponse> {
  const { data } = await http.post<TokenResponse>('/auth/register', { username, password })
  return data
}

export async function fetchMe(): Promise<UserOut> {
  const { data } = await http.get<UserOut>('/auth/me')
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
