import { useEffect, useRef, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeHighlight from 'rehype-highlight';
import 'highlight.js/styles/github-dark.css';
import {
  Bot,
  Check,
  Copy,
  MessageSquarePlus,
  RefreshCw,
  Send,
  Sparkles,
  Square,
  Trash2,
  User,
  Wrench,
} from 'lucide-react';
import { toast } from 'sonner';
import { ApiError } from '@/api/client';
import { chatApi, type ChatMessage } from '@/api/chat';
import { cn } from '@/utils/format';

const SUGGESTED_QUESTIONS = [
  'What is the current CPU, RAM, and disk utilization?',
  'Summarize all active critical or high incidents and their root causes.',
  'Which runbooks are available and when should DB-001 be used?',
  'Are there any pending human approvals right now?',
];

export function CopilotView({ compact = false }: { compact?: boolean }) {
  const queryClient = useQueryClient();
  const [activeConvId, setActiveConvId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState('');
  const [streaming, setStreaming] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const bottomRef = useRef<HTMLDivElement | null>(null);

  const { data: conversations, error: conversationError } = useQuery({
    queryKey: ['chat', 'conversations'],
    queryFn: chatApi.listConversations,
    retry: (count, error) => count < 1 && !(error instanceof ApiError && error.status === 404),
  });

  const chatUnavailable = conversationError instanceof ApiError && conversationError.status === 404;

  const { data: loadedMessages } = useQuery({
    queryKey: ['chat', 'messages', activeConvId],
    queryFn: () => chatApi.getMessages(activeConvId!),
    enabled: Boolean(activeConvId) && !streaming,
  });

  useEffect(() => {
    if (loadedMessages && !streaming) {
      setMessages(loadedMessages);
    }
  }, [loadedMessages, streaming]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, streaming]);

  const deleteMutation = useMutation({
    mutationFn: chatApi.deleteConversation,
    onSuccess: (_, id) => {
      if (activeConvId === id) {
        setActiveConvId(null);
        setMessages([]);
      }
      queryClient.invalidateQueries({ queryKey: ['chat', 'conversations'] });
      toast.success('Conversation deleted');
    },
    onError: (err: Error) => toast.error(err.message),
  });

  const handleNewChat = () => {
    if (streaming) abortRef.current?.abort();
    setActiveConvId(null);
    setMessages([]);
    setErrorMsg(null);
  };

  const sendPrompt = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed || streaming || chatUnavailable) return;

    setErrorMsg(null);
    setInput('');
    setStreaming(true);

    const tempUserId = Date.now();
    const tempAssistantId = tempUserId + 1;

    setMessages((prev) => [
      ...prev,
      {
        id: tempUserId,
        conversation_id: activeConvId || 0,
        role: 'user',
        content: trimmed,
        created_at: new Date().toISOString(),
      },
      {
        id: tempAssistantId,
        conversation_id: activeConvId || 0,
        role: 'assistant',
        content: '',
        provider: 'groq',
        tools_used: [],
        created_at: new Date().toISOString(),
      },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await chatApi.streamMessage(
        { conversation_id: activeConvId, message: trimmed },
        {
          onConversation: (conv) => {
            setActiveConvId(conv.id);
            queryClient.invalidateQueries({ queryKey: ['chat', 'conversations'] });
          },
          onMeta: (provider, toolsUsed) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, provider, tools_used: toolsUsed } : m
              )
            );
          },
          onToken: (token) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, content: m.content + token } : m
              )
            );
          },
          onDone: (provider, toolsUsed) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === tempAssistantId ? { ...m, provider, tools_used: toolsUsed } : m
              )
            );
          },
          onError: (msg) => {
            setErrorMsg(msg);
            setMessages((prev) =>
              prev.filter((m) => !(m.id === tempAssistantId && !m.content))
            );
          },
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== 'AbortError') {
        setErrorMsg((err as Error).message || 'Failed to reach AI Copilot');
        setMessages((prev) =>
          prev.filter((m) => !(m.id === tempAssistantId && !m.content))
        );
      }
    } finally {
      setStreaming(false);
      abortRef.current = null;
    }
  };

  const handleRegenerate = () => {
    const lastUser = [...messages].reverse().find((m) => m.role === 'user');
    if (lastUser) {
      sendPrompt(lastUser.content);
    }
  };

  const handleCopy = (id: string, text: string) => {
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 1500);
  };

  return (
    <div className={cn('flex h-full bg-[#030B17] text-[#F1F5F9]', compact ? 'rounded-2xl overflow-hidden' : 'gap-4')}>
      {/* Conversation History Sidebar (hidden in compact floating mode) */}
      {!compact && (
        <div className="hidden md:flex w-64 flex-col glass-card rounded-2xl p-3 shrink-0">
          <button
            onClick={handleNewChat}
            className="w-full flex items-center justify-center gap-2 px-3 py-2.5 rounded-xl bg-[#00E5FF]/15 hover:bg-[#00E5FF]/25 text-[#00E5FF] border border-[#00E5FF]/35 text-xs font-semibold transition-colors cursor-pointer mb-3"
          >
            <MessageSquarePlus className="w-4 h-4" />
            New Chat
          </button>

          <div className="text-[10px] uppercase tracking-wider text-[#94A3B8] px-2 mb-2">
            Conversations
          </div>
          <div className="flex-1 overflow-y-auto space-y-1 pr-1">
            {(conversations || []).map((c) => (
              <div
                key={c.id}
                onClick={() => {
                  if (!streaming) {
                    setActiveConvId(c.id);
                    setErrorMsg(null);
                  }
                }}
                className={cn(
                  'group flex items-center justify-between px-2.5 py-2 rounded-xl text-xs cursor-pointer transition-colors',
                  activeConvId === c.id
                    ? 'bg-[#8B5CF6]/20 text-[#F1F5F9] border border-[#8B5CF6]/40'
                    : 'text-[#94A3B8] hover:bg-[#0A1929] hover:text-[#F1F5F9]'
                )}
              >
                <span className="truncate flex-1">{c.title}</span>
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    deleteMutation.mutate(c.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 text-[#94A3B8] hover:text-[#FF4757] p-1 cursor-pointer"
                  title="Delete conversation"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Main Chat Area */}
      <div className="flex-1 flex flex-col glass-card rounded-2xl overflow-hidden min-w-0">
        {/* Header */}
        <div className="px-4 py-3 border-b border-[#1B3045] bg-[#06101E]/80 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl bg-gradient-to-br from-[#8B5CF6] to-[#00E5FF] p-[1px]">
              <div className="w-full h-full rounded-[11px] bg-[#06101E] flex items-center justify-center">
                <Sparkles className="w-4 h-4 text-[#00E5FF]" />
              </div>
            </div>
            <div>
              <div className="text-xs font-semibold text-[#F1F5F9]">HealtrixOps AI Copilot</div>
              <div className="text-[10px] text-[#94A3B8]">
                Groq Primary · Gemini Fallback · Live Infra Tools
              </div>
            </div>
          </div>

          {compact && (
            <button
              onClick={handleNewChat}
              className="text-xs text-[#00E5FF] hover:underline flex items-center gap-1 cursor-pointer"
            >
              <MessageSquarePlus className="w-3.5 h-3.5" /> New
            </button>
          )}
        </div>

        {/* Messages */}
        <div className="flex-1 overflow-y-auto p-4 space-y-4">
          {messages.length === 0 ? (
            <div className="h-full flex flex-col items-center justify-center text-center max-w-lg mx-auto space-y-5 py-8">
              <div className="w-12 h-12 rounded-2xl ai-panel-glow flex items-center justify-center text-[#C026D3]">
                <Bot className="w-6 h-6" />
              </div>
              <div>
                <h3 className="text-base font-semibold text-[#F1F5F9]">
                  Ask HealtrixOps AI Copilot
                </h3>
                <p className="text-xs text-[#94A3B8] mt-1">
                  Ask about live infrastructure metrics, active incidents, root cause analysis,
                  runbooks, cybersecurity, or engineering questions.
                </p>
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full">
                {SUGGESTED_QUESTIONS.map((q) => (
                  <button
                    key={q}
                    onClick={() => sendPrompt(q)}
                    className="text-left p-3 rounded-xl bg-[#06101E] hover:bg-[#0A1929] border border-[#1B3045] hover:border-[#00E5FF]/40 text-xs text-[#94A3B8] hover:text-[#F1F5F9] transition-colors cursor-pointer"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((m) => (
              <div
                key={m.id}
                className={cn('flex gap-3', m.role === 'user' ? 'justify-end' : 'justify-start')}
              >
                {m.role === 'assistant' && (
                  <div className="w-7 h-7 rounded-lg bg-[#8B5CF6]/20 border border-[#8B5CF6]/40 flex items-center justify-center text-[#C026D3] shrink-0 mt-0.5">
                    <Bot className="w-4 h-4" />
                  </div>
                )}

                <div
                  className={cn(
                    'max-w-[85%] rounded-2xl px-4 py-3 text-xs space-y-2',
                    m.role === 'user'
                      ? 'bg-[#00E5FF]/15 border border-[#00E5FF]/35 text-[#F1F5F9]'
                      : 'bg-[#06101E] border border-[#1B3045] text-[#F1F5F9]'
                  )}
                >
                  {m.role === 'assistant' && !m.content && streaming ? (
                    <div className="flex items-center gap-1.5 text-[#94A3B8]">
                      <span className="w-1.5 h-1.5 rounded-full bg-[#00E5FF] animate-bounce" />
                      <span className="w-1.5 h-1.5 rounded-full bg-[#00E5FF] animate-bounce [animation-delay:0.15s]" />
                      <span className="w-1.5 h-1.5 rounded-full bg-[#00E5FF] animate-bounce [animation-delay:0.3s]" />
                    </div>
                  ) : (
                    <div className="prose prose-invert prose-xs max-w-none leading-relaxed break-words prose-p:my-1.5 prose-ul:my-1.5 prose-ol:my-1.5 prose-li:my-0.5 prose-pre:bg-[#030B17] prose-pre:border prose-pre:border-[#1B3045] prose-pre:rounded-xl prose-code:text-[#00E5FF]">
                      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeHighlight]}>
                        {m.content}
                      </ReactMarkdown>
                    </div>
                  )}

                  {m.role === 'assistant' && m.content && (
                    <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#1B3045]/70 text-[10px] text-[#94A3B8]">
                      <div className="flex items-center gap-2">
                        {m.provider && (
                          <span className="px-1.5 py-0.5 rounded bg-[#8B5CF6]/15 text-[#A78BFA] border border-[#8B5CF6]/30 uppercase font-semibold">
                            {m.provider}
                          </span>
                        )}
                        {m.tools_used && m.tools_used.length > 0 && (
                          <span className="inline-flex items-center gap-1 text-[#00E5FF]">
                            <Wrench className="w-3 h-3" />
                            {Array.from(new Set(m.tools_used)).join(', ')}
                          </span>
                        )}
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          onClick={() => handleCopy(String(m.id), m.content)}
                          className="p-1 hover:text-[#F1F5F9] cursor-pointer"
                          title="Copy response"
                        >
                          {copiedId === String(m.id) ? (
                            <Check className="w-3.5 h-3.5 text-[#00E5A0]" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>
                        {!streaming && (
                          <button
                            onClick={handleRegenerate}
                            className="p-1 hover:text-[#F1F5F9] cursor-pointer"
                            title="Regenerate"
                          >
                            <RefreshCw className="w-3.5 h-3.5" />
                          </button>
                        )}
                      </div>
                    </div>
                  )}
                </div>

                {m.role === 'user' && (
                  <div className="w-7 h-7 rounded-lg bg-[#00E5FF]/15 border border-[#00E5FF]/35 flex items-center justify-center text-[#00E5FF] shrink-0 mt-0.5">
                    <User className="w-4 h-4" />
                  </div>
                )}
              </div>
            ))
          )}

          {(errorMsg || chatUnavailable) && (
            <div className="p-3 rounded-xl bg-[#FF4757]/10 border border-[#FF4757]/40 text-xs text-[#FF4757] flex items-center justify-between gap-3">
              <span>{chatUnavailable ? 'This backend does not provide the Copilot chat API.' : errorMsg}</span>
              <button
                onClick={handleRegenerate}
                className="px-2.5 py-1 rounded-lg bg-[#FF4757]/20 text-[#F1F5F9] hover:bg-[#FF4757]/30 cursor-pointer shrink-0"
              >
                Retry
              </button>
            </div>
          )}

          <div ref={bottomRef} />
        </div>

        {/* Input */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendPrompt(input);
          }}
          className="p-3 border-t border-[#1B3045] bg-[#06101E]/80 flex items-center gap-2"
        >
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask HealtrixOps AI Copilot anything..."
            disabled={streaming || chatUnavailable}
            className="flex-1 px-3.5 py-2.5 rounded-xl bg-[#0A1929] border border-[#1B3045] text-xs text-[#F1F5F9] placeholder:text-[#94A3B8]/70 focus:outline-none focus:border-[#00E5FF]/60"
          />
          {streaming ? (
            <button
              type="button"
              onClick={() => abortRef.current?.abort()}
              className="p-2.5 rounded-xl bg-[#FF4757]/20 border border-[#FF4757]/40 text-[#FF4757] hover:bg-[#FF4757]/30 cursor-pointer"
              title="Stop generation"
            >
              <Square className="w-4 h-4" />
            </button>
          ) : (
            <button
              type="submit"
              disabled={!input.trim() || chatUnavailable}
              className="p-2.5 rounded-xl bg-[#00E5FF] hover:bg-[#00E5FF]/90 disabled:opacity-40 text-[#030B17] cursor-pointer"
              title="Send message"
            >
              <Send className="w-4 h-4" />
            </button>
          )}
        </form>
      </div>
    </div>
  );
}
