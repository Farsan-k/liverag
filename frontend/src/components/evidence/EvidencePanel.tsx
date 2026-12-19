import { FileText } from 'lucide-react';
import type { CalculationInfo, EvidenceItem, VerificationInfo } from '@/types';
import { Badge, VerificationBadge } from '@/components/common/Badge';

const dash = <span className="text-muted">Not provided</span>;

export function EvidenceCard({ item, index }: { item: EvidenceItem; index?: number }) {
  const value = item.value !== undefined ? `${item.currency ? item.currency + ' ' : ''}${item.value}${item.unit ? ' ' + item.unit : ''}` : undefined;
  return (
    <article className="rounded-xl border border-line p-4">
      <header className="flex flex-wrap items-center gap-2">
        <FileText className="h-4 w-4 text-muted" />
        <p className="min-w-0 flex-1 truncate text-sm font-medium">{item.documentName ?? (index !== undefined ? `Evidence ${index + 1}` : 'Evidence')}</p>
        {item.page !== undefined && <Badge>Page {item.page}</Badge>}
        {item.score !== undefined && <Badge tone="info">Relevance {item.score.toFixed(2)}</Badge>}
      </header>
      {(item.metric || value || item.period || item.company) && (
        <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-2 text-sm sm:grid-cols-4">
          <div><dt className="text-xs text-muted">Company</dt><dd>{item.company ?? dash}</dd></div>
          <div><dt className="text-xs text-muted">Metric</dt><dd>{item.metric ?? dash}</dd></div>
          <div><dt className="text-xs text-muted">Extracted value</dt><dd className="tnum font-medium">{value ?? dash}</dd></div>
          <div><dt className="text-xs text-muted">Period</dt><dd>{item.period ?? dash}</dd></div>
        </dl>
      )}
      {item.source && <p className="mt-2 break-words text-xs text-muted">Source: {item.source}</p>}
      {item.text && <blockquote className="mt-3 whitespace-pre-wrap break-words border-l-2 border-accent/50 pl-3 text-sm text-muted">{item.text}</blockquote>}
    </article>
  );
}

export function CalculationBlock({ calc }: { calc: CalculationInfo }) {
  return (
    <div className="space-y-3">
      {calc.summary && <p className="whitespace-pre-wrap text-sm text-muted">{calc.summary}</p>}
      {calc.formula && (
        <div>
          <p className="mb-1 text-xs text-muted">Formula</p>
          <code className="block overflow-x-auto rounded-lg bg-surface-2 px-3 py-2 font-mono text-sm">{calc.formula}</code>
        </div>
      )}
      {calc.inputs.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-line">
          <table className="w-full text-sm">
            <thead><tr><th className="th">Input</th><th className="th text-right">Value</th></tr></thead>
            <tbody className="divide-y divide-line">
              {calc.inputs.map((i, n) => (
                <tr key={n}><td className="px-4 py-2">{i.label}</td><td className="tnum px-4 py-2 text-right font-mono">{i.value}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {calc.result && (
        <div className="flex items-baseline justify-between rounded-lg bg-accent-soft px-4 py-3">
          <span className="text-sm text-muted">Result</span>
          <span className="tnum font-mono text-lg font-semibold">{calc.result}</span>
        </div>
      )}
    </div>
  );
}

export function VerificationBlock({ v }: { v: VerificationInfo }) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <VerificationBadge status={v.status} />
      <p className="text-sm text-muted">
        {v.message ?? (v.status === 'not_available' ? 'The backend did not return a verification result for this answer.' : v.status === 'verified' ? 'The backend reports this calculation as verified.' : v.status === 'failed' ? 'The backend reports a mismatch. Treat the numbers with caution.' : 'Verification has not finished.')}
      </p>
    </div>
  );
}
