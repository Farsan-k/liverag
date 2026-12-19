import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { toApiError } from '@/services/api';
import { askQuestion } from '@/services/researchService';
import type { ChatMessage, Conversation } from '@/types';
import { truncate, uid } from '@/utils/format';
import { readJSON, writeJSON } from '@/utils/storage';

export interface HistoryEntry {
  conversationId: string;
  question: ChatMessage;
  answer?: ChatMessage;
  company?: string;
  status: 'answered' | 'failed' | 'pending';
}

interface Ctx {
  conversations: Conversation[];
  history: HistoryEntry[];
  ask: (question: string, conversationId?: string) => Promise<string>;
  retry: (conversationId: string, answerId: string) => Promise<void>;
  deleteConversation: (id: string) => void;
  renameConversation: (id: string, title: string) => void;
  deleteExchange: (conversationId: string, questionId: string) => void;
  clearAll: () => void;
  findMessage: (messageId: string) => { conversation: Conversation; message: ChatMessage } | undefined;
}

const ResearchContext = createContext<Ctx | null>(null);

function sanitize(list: Conversation[]): Conversation[] {
  // A page reload mid-request leaves "pending" messages that can never finish.
  return list.map((c) => ({
    ...c,
    messages: c.messages.map((m) => (m.status === 'pending' ? { ...m, status: 'error' as const, error: 'This request was interrupted by a page reload. Ask again to retry.' } : m)),
  }));
}

export function ResearchProvider({ children }: { children: ReactNode }) {
  const [conversations, setConversations] = useState<Conversation[]>(() => sanitize(readJSON<Conversation[]>('conversations', [])));
  useEffect(() => writeJSON('conversations', conversations), [conversations]);

  const patchMessage = useCallback((cid: string, mid: string, patch: Partial<ChatMessage>) => {
    setConversations((prev) =>
      prev.map((c) => (c.id === cid ? { ...c, updatedAt: new Date().toISOString(), messages: c.messages.map((m) => (m.id === mid ? { ...m, ...patch } : m)) } : c)),
    );
  }, []);

  const run = useCallback(
    async (cid: string, answerId: string, question: string) => {
      try {
        const result = await askQuestion(question);
        patchMessage(cid, answerId, { status: 'done', result, content: result.answer, error: undefined });
      } catch (e) {
        patchMessage(cid, answerId, { status: 'error', error: toApiError(e).message });
      }
    },
    [patchMessage],
  );

  const ask = useCallback<Ctx['ask']>(
    async (question, conversationId) => {
      const now = new Date().toISOString();
      const userMsg: ChatMessage = { id: uid(), role: 'user', content: question, createdAt: now, status: 'done' };
      const answerMsg: ChatMessage = { id: uid(), role: 'assistant', content: '', createdAt: now, status: 'pending', question };
      const cid = conversationId ?? uid();
      setConversations((prev) => {
        const existing = prev.find((c) => c.id === cid);
        if (existing) return prev.map((c) => (c.id === cid ? { ...c, updatedAt: now, messages: [...c.messages, userMsg, answerMsg] } : c));
        return [{ id: cid, title: truncate(question, 52), createdAt: now, updatedAt: now, messages: [userMsg, answerMsg] }, ...prev];
      });
      void run(cid, answerMsg.id, question);
      return cid;
    },
    [run],
  );

  const retry = useCallback<Ctx['retry']>(
    async (cid, answerId) => {
      const conv = conversations.find((c) => c.id === cid);
      const msg = conv?.messages.find((m) => m.id === answerId);
      if (!msg?.question) return;
      patchMessage(cid, answerId, { status: 'pending', error: undefined });
      await run(cid, answerId, msg.question);
    },
    [conversations, patchMessage, run],
  );

  const deleteConversation = useCallback((id: string) => setConversations((p) => p.filter((c) => c.id !== id)), []);
  const renameConversation = useCallback((id: string, title: string) => setConversations((p) => p.map((c) => (c.id === id ? { ...c, title: title.trim() || c.title } : c))), []);
  const deleteExchange = useCallback((cid: string, qid: string) => {
    setConversations((prev) =>
      prev
        .map((c) => {
          if (c.id !== cid) return c;
          const i = c.messages.findIndex((m) => m.id === qid);
          if (i < 0) return c;
          const drop = c.messages[i + 1]?.role === 'assistant' ? 2 : 1;
          return { ...c, messages: [...c.messages.slice(0, i), ...c.messages.slice(i + drop)] };
        })
        .filter((c) => c.messages.length > 0),
    );
  }, []);
  const clearAll = useCallback(() => setConversations([]), []);

  const findMessage = useCallback<Ctx['findMessage']>(
    (messageId) => {
      for (const conversation of conversations) {
        const message = conversation.messages.find((m) => m.id === messageId);
        if (message) return { conversation, message };
      }
      return undefined;
    },
    [conversations],
  );

  const history = useMemo<HistoryEntry[]>(() => {
    const out: HistoryEntry[] = [];
    for (const c of conversations) {
      c.messages.forEach((m, i) => {
        if (m.role !== 'user') return;
        const answer = c.messages[i + 1]?.role === 'assistant' ? c.messages[i + 1] : undefined;
        const company = answer?.result?.evidence.find((e) => e.company)?.company;
        out.push({ conversationId: c.id, question: m, answer, company, status: !answer || answer.status === 'pending' ? 'pending' : answer.status === 'error' ? 'failed' : 'answered' });
      });
    }
    return out.sort((a, b) => b.question.createdAt.localeCompare(a.question.createdAt));
  }, [conversations]);

  const value = useMemo(
    () => ({ conversations, history, ask, retry, deleteConversation, renameConversation, deleteExchange, clearAll, findMessage }),
    [conversations, history, ask, retry, deleteConversation, renameConversation, deleteExchange, clearAll, findMessage],
  );
  return <ResearchContext.Provider value={value}>{children}</ResearchContext.Provider>;
}

export function useResearch(): Ctx {
  const ctx = useContext(ResearchContext);
  if (!ctx) throw new Error('useResearch must be used inside ResearchProvider');
  return ctx;
}
