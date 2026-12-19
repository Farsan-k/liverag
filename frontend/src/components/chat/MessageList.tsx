import { useEffect, useRef } from 'react';
import { AlertCircle, RotateCw } from 'lucide-react';
import type { Conversation } from '@/types';
import { Button } from '@/components/common/Button';
import { Spinner } from '@/components/common/Feedback';
import { AnswerCard } from './AnswerCard';

export function MessageList({ conversation, onRetry }: { conversation: Conversation; onRetry: (answerId: string) => void }) {
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [conversation.messages.length, conversation.messages[conversation.messages.length - 1]?.status]);

  return (
    <div className="mx-auto w-full max-w-3xl space-y-5 px-4 py-6">
      {conversation.messages.map((m) =>
        m.role === 'user' ? (
          <div key={m.id} className="flex justify-end">
            <p className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-navy-800 px-4 py-2.5 text-sm text-white">{m.content}</p>
          </div>
        ) : m.status === 'pending' ? (
          <div key={m.id} className="card px-5 py-4"><Spinner label="Searching your filings and drafting an answer…" /></div>
        ) : m.status === 'error' ? (
          <div key={m.id} className="card flex flex-wrap items-start gap-3 border-bad/40 px-5 py-4" role="alert">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-bad" />
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium">The question couldn't be answered</p>
              <p className="mt-0.5 break-words text-sm text-muted">{m.error}</p>
            </div>
            <Button size="sm" onClick={() => onRetry(m.id)}><RotateCw className="h-4 w-4" />Retry</Button>
          </div>
        ) : m.result ? (
          <AnswerCard key={m.id} result={m.result} question={m.question} messageId={m.id} createdAt={m.createdAt} />
        ) : null,
      )}
      <div ref={end} />
    </div>
  );
}
