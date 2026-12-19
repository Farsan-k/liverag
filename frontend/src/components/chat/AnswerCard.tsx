import { useState, type ReactNode } from 'react';
import { Link } from 'react-router-dom';
import { Check, ChevronDown, Copy, ShieldCheck } from 'lucide-react';
import type { AskResult } from '@/types';
import { Markdown } from '@/components/common/Markdown';
import { Button } from '@/components/common/Button';
import { Badge, VerificationBadge } from '@/components/common/Badge';
import { CalculationBlock, EvidenceCard, VerificationBlock } from '@/components/evidence/EvidencePanel';
import { copyToClipboard, relativeTime } from '@/utils/format';
import { useNotify } from '@/context/NotificationContext';
import { cn } from '@/utils/cn';

function Section({ title, badge, empty, defaultOpen = true, children }: { title: string; badge?: ReactNode; empty?: string; defaultOpen?: boolean; children?: ReactNode }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <section className="border-t border-line first:border-0">
      <button onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center gap-2 px-5 py-3 text-left">
        <h3 className="flex-1 text-sm font-semibold">{title}</h3>
        {badge}
        <ChevronDown className={cn('h-4 w-4 text-muted transition-transform', open && 'rotate-180')} />
      </button>
      {open && <div className="px-5 pb-4">{empty ? <p className="text-sm text-muted">{empty}</p> : children}</div>}
    </section>
  );
}

export function toPlainText(question: string | undefined, r: AskResult): string {
  const parts: string[] = [];
  if (question) parts.push(`Q: ${question}`);
  parts.push(r.answer);
  if (r.analysis) parts.push(`\nFinancial analysis\n${r.analysis}`);
  if (r.calculation) parts.push(`\nCalculation\n${[r.calculation.formula, r.calculation.summary, r.calculation.result && `Result: ${r.calculation.result}`].filter(Boolean).join('\n')}`);
  parts.push(`\nVerification: ${r.verification.status.replace('_', ' ')}`);
  return parts.join('\n');
}

export function AnswerCard({ result, question, messageId, createdAt }: { result: AskResult; question?: string; messageId: string; createdAt: string }) {
  const [copied, setCopied] = useState(false);
  const [all, setAll] = useState(false);
  const { notify } = useNotify();

  const derivedCitations = result.citations.length
    ? []
    : result.evidence.filter((e) => e.documentName).map((e) => ({ ...e, text: undefined, metric: undefined, value: undefined }));
  const evidenceShown = all ? result.evidence : result.evidence.slice(0, 3);

  const copy = async () => {
    const ok = await copyToClipboard(toPlainText(question, result));
    setCopied(ok);
    if (!ok) notify({ type: 'error', title: 'Could not copy', message: 'Your browser blocked clipboard access.' });
    window.setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="card overflow-hidden">
      <Section title="Direct answer">{result.answer ? <Markdown>{result.answer}</Markdown> : <p className="text-sm text-muted">The backend returned an empty answer.</p>}</Section>
      <Section title="Financial analysis" empty={result.analysis ? undefined : 'The backend did not return a separate analysis for this answer.'}>
        {result.analysis && <Markdown>{result.analysis}</Markdown>}
      </Section>
      <Section title="Calculation" empty={result.calculation ? undefined : 'No calculation was returned. This question may not have needed one.'}>
        {result.calculation && <CalculationBlock calc={result.calculation} />}
      </Section>
      <Section title="Supporting evidence" badge={result.evidence.length > 0 ? <Badge>{result.evidence.length}</Badge> : undefined} empty={result.evidence.length ? undefined : 'No evidence passages were returned with this answer.'}>
        <div className="space-y-3">
          {evidenceShown.map((e, i) => <EvidenceCard key={i} item={e} index={i} />)}
          {result.evidence.length > 3 && <Button size="sm" onClick={() => setAll(!all)}>{all ? 'Show fewer' : `Show all ${result.evidence.length}`}</Button>}
        </div>
      </Section>
      <Section title="Source citations" defaultOpen={result.citations.length > 0} empty={result.citations.length || derivedCitations.length ? undefined : 'No citations were returned with this answer.'}>
        {result.citations.length > 0 ? (
          <ul className="space-y-2">{result.citations.map((c, i) => <li key={i}><EvidenceCard item={c} /></li>)}</ul>
        ) : (
          <>
            <p className="mb-2 text-xs text-muted">The backend sent no separate citations. These are the source documents attached to the evidence above.</p>
            <ul className="space-y-1 text-sm">
              {derivedCitations.map((c, i) => <li key={i}>{c.documentName}{c.page !== undefined ? `, page ${c.page}` : ''}</li>)}
            </ul>
          </>
        )}
      </Section>
      <Section title="Verification status" badge={<VerificationBadge status={result.verification.status} />}>
        <VerificationBlock v={result.verification} />
      </Section>
      <footer className="flex flex-wrap items-center gap-2 border-t border-line bg-surface-2/50 px-5 py-2.5">
        <Button size="sm" variant="ghost" onClick={copy}>
          {copied ? <Check className="h-4 w-4 text-ok" /> : <Copy className="h-4 w-4" />}
          {copied ? 'Copied' : 'Copy response'}
        </Button>
        <Link to={`/evidence/${messageId}`} className="inline-flex h-8 items-center gap-2 rounded-lg px-3 text-sm font-medium text-muted hover:bg-surface-2 hover:text-ink">
          <ShieldCheck className="h-4 w-4" />
          Open in evidence view
        </Link>
        <span className="ml-auto text-xs text-muted">{relativeTime(createdAt)}</span>
      </footer>
    </div>
  );
}
