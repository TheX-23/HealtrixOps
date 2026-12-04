import { ApiError, apiClient, isLocalHostUrl, unwrap } from './client';
import { useAppStore } from '@/store/useAppStore';
import type { ApiEnvelope } from '@/types/api';

export interface ChatConversation {
  id: number;
  title: string;
  created_at: string;
  updated_at: string;
}

export interface ChatMessage {
  id: number;
  conversation_id: number;
  role: 'user' | 'assistant';
  content: string;
  provider?: string | null;
  tools_used?: string[];
  created_at: string;
}

export function getSessionId(): string {
  const key = 'healtrixops-session-id';
  let sid = localStorage.getItem(key);
  if (!sid || sid.length < 8) {
    sid = `sess_${crypto.randomUUID()}`;
    localStorage.setItem(key, sid);
  }
  return sid;
}

function sessionHeaders() {
  return { 'X-Session-ID': getSessionId() };
}

export const chatApi = {
  listConversations: () =>
    unwrap(
      apiClient.get<ApiEnvelope<ChatConversation[]>>('/api/chat/conversations', {
        headers: sessionHeaders(),
      })
    ),

  createConversation: (title = 'New Conversation') =>
    unwrap(
      apiClient.post<ApiEnvelope<ChatConversation>>(
        '/api/chat/conversations',
        { title },
        { headers: sessionHeaders() }
      )
    ),

  getMessages: (conversationId: number) =>
    unwrap(
      apiClient.get<ApiEnvelope<ChatMessage[]>>(
        `/api/chat/conversations/${conversationId}/messages`,
        { headers: sessionHeaders() }
      )
    ),

  deleteConversation: (conversationId: number) =>
    unwrap(
      apiClient.delete<ApiEnvelope<{ deleted: boolean }>>(
        `/api/chat/conversations/${conversationId}`,
        { headers: sessionHeaders() }
      )
    ),

  async streamMessage(
    payload: { conversation_id?: number | null; message: string },
    callbacks: {
      onConversation?: (conv: ChatConversation) => void;
      onMeta?: (provider: string, toolsUsed: string[]) => void;
      onToken: (token: string) => void;
      onDone?: (provider: string, toolsUsed: string[]) => void;
      onError: (message: string) => void;
    },
    signal?: AbortSignal
  ) {
    const { apiBaseUrl, authToken, clearAuthSession } = useAppStore.getState();
    const baseUrl = apiBaseUrl.replace(/\/+$/, '');
    if (!authToken || (!isLocalHostUrl(baseUrl) && !baseUrl.startsWith('https://'))) {
      throw new ApiError('Sign in over a secure connection to use Copilot.');
    }
    const res = await fetch(`${baseUrl}/api/chat/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${authToken}`,
        'X-Session-ID': getSessionId(),
      },
      body: JSON.stringify(payload),
      signal,
    });

    if (res.status === 401 && useAppStore.getState().authToken === authToken) {
      clearAuthSession('Authentication required or token rejected. Please sign in.');
    }
    if (!res.ok || !res.body) {
      const text = await res.text().catch(() => '');
      throw new Error(text || `HTTP ${res.status}`);
    }

    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });

      const parts = buffer.split('\n\n');
      buffer = parts.pop() || '';

      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith('data:')) continue;
        const jsonStr = line.slice(5).trim();
        if (!jsonStr) continue;
        try {
          const evt = JSON.parse(jsonStr);
          if (evt.type === 'conversation' && evt.conversation) {
            callbacks.onConversation?.(evt.conversation);
          } else if (evt.type === 'meta') {
            callbacks.onMeta?.(evt.provider || 'groq', evt.tools_used || []);
          } else if (evt.type === 'token' && evt.content) {
            callbacks.onToken(evt.content);
          } else if (evt.type === 'done') {
            callbacks.onDone?.(evt.provider || 'groq', evt.tools_used || []);
          } else if (evt.type === 'error') {
            callbacks.onError(evt.message || 'AI provider error');
          }
        } catch {
          // ignore malformed SSE chunk
        }
      }
    }
  },
};
