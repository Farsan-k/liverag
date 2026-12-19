import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronDown, Copy, ExternalLink, History, Search, ShieldCheck, Trash2 } from 'lucide-react';
import { useResearch, type HistoryEntry } from '@/context/ResearchContext';
import { useNotify } from '@/context/NotificationContext';
import { Badge, VerificationBadge } from '@/components/common/Badge';
import { Button, IconButton, LinkButton } from '@/components/common/Button';
import { Card, PageHeader } from '@/components/common/Card';
import { ConfirmDialog } from '@/components/common/Dialog';
import { Banner, EmptyState } from '@/components/common/Feedback';
import { Select, TextInput } from '@/components/common/Fields';
import { Markdown } from '@/components/common/Markdown';
import { copyToClipboard, formatDateTime, truncate } from '@/utils/format';
import { cn } from '@/utils/cn';

const STATUS = { answered: { tone: 'ok', label: 'Answered' }, failed: { tone: 'bad', label: 'Failed' }, pending: { tone: 'info', label: 'Pending' } } as const;

export default function ResearchHistory() {
  const { history, deleteExchange, clearAll } = useResearch();
  const { notify } = useNotify();
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('all');
  const [open, setOpen] = useState<string | null>(null);
  const [toDelete, setToDelete] = useState<HistoryEntry | null>(null);
  const [clearing, setClearing] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);

  const rows = useMemo(() => history.filter((h) => (status === 'all' || h.status === status) && (!q.trim() || `${h.question.content} ${h.answer?.content ?? ''} ${h.company ?? ''}`.toLowerCase().includes(q.trim().toLowerCase()))), [history, q, status]);

  const copy = async (h: HistoryEntry) => {
    const text = h.answer?.result?.answer ?? h.answer?.content;
    if (!text) return;
    const ok = await copyToClipboard(text);
    if (ok) { setCopied(h.question.id); window.setTimeout(() => setCopied(null), 1600); } else notify({ type: 'error', title: 'Could not copy' });
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Research history" description="Questions you've asked and the answers you received." actions={history.length > 0 ? <Button size="sm" onClick={() => setClearing(true)}><Trash2 className="h-4 w-4" />Clear all</Button> : undefined} />
      <Banner>History is stored in this browser only. The backend doesn't provide persistent research history, so clearing browser data removes it.</Banner>

      {history.length === 0 ? (
        <Card><EmptyState icon={<History className="h-6 w-6" />} title="No research yet" description="Ask a question in AI Research Chat and it will be saved here." action={<LinkButton to="/chat" variant="primary">Ask AI</LinkButton>} /></Card>
      ) : (
        <Card bodyClassName="p-0" title={`${rows.length} ${rows.length === 1 ? 'entry' : 'entries'}`} actions={
          <>
            <div className="relative w-56"><Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" /><TextInput className="h-9 pl-9" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search history" aria-label="Search history" /></div>
            <div className="w-36"><Select className="h-9 py-1.5" value={status} onChange={(e) => setStatus(e.target.value)} aria-label="Status"><option value="all">All statuses</option><option value="answered">Answered</option><option value="failed">Failed</option><option value="pending">Pending</option></Select></div>
          </>
        }>
          {rows.length === 0 ? <EmptyState icon={<Search className="h-6 w-6" />} title="Nothing matches" action={<Button onClick={() => { setQ(''); setStatus('all'); }}>Clear filters</Button>} /> : (
            <ul className="divide-y divide-line">
              {rows.map((h) => {
                const s = STATUS[h.status];
                const expanded = open === h.question.id;
                const preview = h.answer?.result?.answer ?? h.answer?.error ?? '';
                return (
                  <li key={h.question.id} className="px-5 py-4">
                    <div className="flex items-start gap-3">
                      <div className="min-w-0 flex-1">
                        <p className="font-medium">{h.question.content}</p>
                        <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-muted">
                          <span>{formatDateTime(h.question.createdAt)}</span>
                          <Badge tone={s.tone}>{s.label}</Badge>
                          {h.company && <Badge>{h.company}</Badge>}
                          {h.answer?.result && <VerificationBadge status={h.answer.result.verification.status} />}
                        </div>
                        {!expanded && preview && <p className="mt-2 text-sm text-muted">{truncate(preview.replace(/[#*`>|]/g, ''), 200)}</p>}
                      </div>
                      <div className="flex shrink-0 items-center">
                        <IconButton label={expanded ? 'Hide answer' : 'Review answer'} onClick={() => setOpen(expanded ? null : h.question.id)}><ChevronDown className={cn('h-4 w-4 transition-transform', expanded && 'rotate-180')} /></IconButton>
                        <IconButton label="Copy answer" disabled={!h.answer?.result} onClick={() => void copy(h)}>{copied === h.question.id ? <Check className="h-4 w-4 text-ok" /> : <Copy className="h-4 w-4" />}</IconButton>
                        <Link to={`/chat/${h.conversationId}`} aria-label="Open in chat" title="Open in chat" className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted hover:bg-surface-2 hover:text-ink"><ExternalLink className="h-4 w-4" /></Link>
                        {h.answer?.result && <Link to={`/evidence/${h.answer.id}`} aria-label="Open evidence" title="Open evidence" className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted hover:bg-surface-2 hover:text-ink"><ShieldCheck className="h-4 w-4" /></Link>}
                        <IconButton label="Delete entry" className="hover:text-bad" onClick={() => setToDelete(h)}><Trash2 className="h-4 w-4" /></IconButton>
                      </div>
                    </div>
                    {expanded && <div className="mt-3 rounded-xl bg-surface-2/60 p-4">{h.answer?.result ? <Markdown>{h.answer.result.answer}</Markdown> : <p className="text-sm text-muted">{preview || 'No answer yet.'}</p>}</div>}
                  </li>
                );
              })}
            </ul>
          )}
        </Card>
      )}

      <ConfirmDialog open={toDelete !== null} title="Delete this entry?" message="The question and its answer will be removed from this browser." onCancel={() => setToDelete(null)} onConfirm={() => { if (toDelete) deleteExchange(toDelete.conversationId, toDelete.question.id); setToDelete(null); }} />
      <ConfirmDialog open={clearing} title="Clear all research history?" confirmLabel="Clear all" message="Every saved conversation and answer will be removed from this browser. This can't be undone." onCancel={() => setClearing(false)} onConfirm={() => { clearAll(); setClearing(false); }} />
    </div>
  );
}
