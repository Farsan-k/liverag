import { useEffect, useRef, useState } from 'react';
import { ArrowUp } from 'lucide-react';
import { cn } from '@/utils/cn';

export function ChatInput({ onSend, disabled, initialValue = '' }: { onSend: (text: string) => void; disabled?: boolean; initialValue?: string }) {
  const [text, setText] = useState(initialValue);
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    if (initialValue) setText(initialValue);
  }, [initialValue]);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight, 180) + 'px';
  }, [text]);

  const send = () => {
    const t = text.trim();
    if (!t || disabled) return;
    onSend(t);
    setText('');
  };

  return (
    <div className="border-t border-line bg-surface px-4 py-3">
      <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-line bg-bg p-2 focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/25">
        <textarea
          ref={ref}
          value={text}
          rows={1}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              send();
            }
          }}
          placeholder="Ask about revenue, margins, cash flow, or compare years…"
          aria-label="Your question"
          className="max-h-44 min-h-[2.5rem] flex-1 resize-none bg-transparent px-2 py-2 text-sm outline-none placeholder:text-muted/70"
        />
        <button onClick={send} disabled={disabled || !text.trim()} aria-label="Send question" className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-accent text-white transition-opacity dark:text-navy-950', (disabled || !text.trim()) && 'opacity-40')}>
          <ArrowUp className="h-5 w-5" />
        </button>
      </div>
      <p className="mx-auto mt-1.5 max-w-3xl px-1 text-xs text-muted">Enter to send, Shift+Enter for a new line. Answers come from your uploaded documents; check the evidence before relying on a figure.</p>
    </div>
  );
}
