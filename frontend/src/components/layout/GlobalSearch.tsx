import { useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, MessageSquareText, Search, TextSearch } from 'lucide-react';
import { useDocuments } from '@/context/DocumentsContext';
import { useResearch } from '@/context/ResearchContext';
import { truncate } from '@/utils/format';
import { NAV } from './nav';

interface Result {
  key: string;
  group: string;
  label: string;
  hint?: string;
  icon: JSX.Element;
  to: string;
}

export function GlobalSearch() {
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLInputElement>(null);
  const box = useRef<HTMLDivElement>(null);
  const nav = useNavigate();
  const { documents } = useDocuments();
  const { history } = useResearch();

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement).tagName;
      if (e.key === '/' && tag !== 'INPUT' && tag !== 'TEXTAREA' && tag !== 'SELECT') {
        e.preventDefault();
        ref.current?.focus();
      }
    };
    const onClick = (e: MouseEvent) => !box.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener('keydown', onKey);
    document.addEventListener('mousedown', onClick);
    return () => {
      document.removeEventListener('keydown', onKey);
      document.removeEventListener('mousedown', onClick);
    };
  }, []);

  const results = useMemo<Result[]>(() => {
    const t = q.trim().toLowerCase();
    if (!t) return [];
    const out: Result[] = [];
    NAV.filter((n) => n.label.toLowerCase().includes(t)).slice(0, 3).forEach((n) => out.push({ key: 'p' + n.to, group: 'Pages', label: n.label, icon: <n.icon className="h-4 w-4" />, to: n.to }));
    documents
      .filter((d) => `${d.name} ${d.company ?? ''} ${d.fiscalYear ?? ''}`.toLowerCase().includes(t))
      .slice(0, 4)
      .forEach((d) => out.push({ key: 'd' + d.id, group: 'Documents', label: d.name, hint: [d.company, d.fiscalYear].filter(Boolean).join(' · '), icon: <FileText className="h-4 w-4" />, to: `/documents/${encodeURIComponent(d.id)}` }));
    history
      .filter((h) => h.question.content.toLowerCase().includes(t))
      .slice(0, 3)
      .forEach((h) => out.push({ key: 'h' + h.question.id, group: 'Past questions', label: truncate(h.question.content, 70), icon: <MessageSquareText className="h-4 w-4" />, to: `/chat/${h.conversationId}` }));
    out.push({ key: 'content', group: 'Search', label: `Search document contents for “${q.trim()}”`, icon: <TextSearch className="h-4 w-4" />, to: `/documents?tab=search&q=${encodeURIComponent(q.trim())}` });
    return out;
  }, [q, documents, history]);

  const go = (to: string) => {
    nav(to);
    setOpen(false);
    setQ('');
    ref.current?.blur();
  };

  let lastGroup = '';
  return (
    <div ref={box} className="relative w-full max-w-md">
      <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
      <input
        ref={ref}
        value={q}
        onChange={(e) => {
          setQ(e.target.value);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === 'Escape') setOpen(false);
          if (e.key === 'Enter' && results[0]) go(results[0].to);
        }}
        placeholder="Search documents, questions, pages"
        aria-label="Global search"
        className="input h-9 pl-9 pr-8"
      />
      <kbd className="pointer-events-none absolute right-2 top-1/2 hidden -translate-y-1/2 rounded border border-line px-1.5 text-[11px] text-muted sm:block">/</kbd>
      {open && results.length > 0 && (
        <div className="absolute left-0 right-0 top-11 z-40 max-h-96 overflow-y-auto rounded-xl border border-line bg-surface p-1.5 shadow-pop">
          {results.map((r) => {
            const header = r.group !== lastGroup ? <p className="px-2.5 pb-1 pt-2 text-xs font-medium text-muted">{r.group}</p> : null;
            lastGroup = r.group;
            return (
              <div key={r.key}>
                {header}
                <button onClick={() => go(r.to)} className="flex w-full items-center gap-3 rounded-lg px-2.5 py-2 text-left text-sm hover:bg-surface-2">
                  <span className="text-muted">{r.icon}</span>
                  <span className="min-w-0 flex-1 truncate">{r.label}</span>
                  {r.hint && <span className="hidden truncate text-xs text-muted sm:block">{r.hint}</span>}
                </button>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
