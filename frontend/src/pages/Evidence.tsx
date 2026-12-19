import { Link, useNavigate, useParams } from 'react-router-dom';
import { ShieldCheck } from 'lucide-react';
import { useResearch } from '@/context/ResearchContext';
import { Card, PageHeader } from '@/components/common/Card';
import { VerificationBadge } from '@/components/common/Badge';
import { LinkButton } from '@/components/common/Button';
import { EmptyState } from '@/components/common/Feedback';
import { CalculationBlock, EvidenceCard, VerificationBlock } from '@/components/evidence/EvidencePanel';
import { formatDateTime, truncate } from '@/utils/format';
import { cn } from '@/utils/cn';

export default function Evidence() {
  const { messageId } = useParams();
  const nav = useNavigate();
  const { history, findMessage } = useResearch();
  const answered = history.filter((h) => h.answer?.result);
  const found = messageId ? findMessage(messageId) : undefined;
  const result = found?.message.result;

  return (
    <div className="space-y-6">
      <PageHeader title="Evidence and verification" description="Trace each answer back to the passages, calculations and checks behind it." />
      {answered.length === 0 ? (
        <Card><EmptyState icon={<ShieldCheck className="h-6 w-6" />} title="No answers to inspect yet" description="Ask a question in AI Research Chat. Its evidence, calculation and verification result will appear here." action={<LinkButton to="/chat" variant="primary">Ask AI</LinkButton>} /></Card>
      ) : (
        <div className="grid gap-6 lg:grid-cols-[18rem_1fr]">
          <Card title="Answers" bodyClassName="p-2" className="self-start">
            <ul className="max-h-[60vh] space-y-0.5 overflow-y-auto">
              {answered.map((h) => (
                <li key={h.answer!.id}>
                  <button onClick={() => nav(`/evidence/${h.answer!.id}`)} className={cn('w-full rounded-lg px-3 py-2.5 text-left hover:bg-surface-2', messageId === h.answer!.id && 'bg-accent-soft')}>
                    <span className="block text-sm font-medium">{truncate(h.question.content, 64)}</span>
                    <span className="mt-1 flex items-center gap-2 text-xs text-muted"><VerificationBadge status={h.answer!.result!.verification.status} />{h.answer!.result!.evidence.length} evidence</span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>

          {!messageId ? (
            <Card><EmptyState icon={<ShieldCheck className="h-6 w-6" />} title="Choose an answer" description="Select one on the left to see its evidence and verification." /></Card>
          ) : !found || !result ? (
            <Card><EmptyState icon={<ShieldCheck className="h-6 w-6" />} title="That answer isn't available" description="It may have been deleted or is still being generated." action={<LinkButton to="/evidence">Back to the list</LinkButton>} /></Card>
          ) : (
            <div className="min-w-0 space-y-6">
              <Card title={found.message.question ?? 'Answer'} subtitle={formatDateTime(found.message.createdAt)} actions={<Link className="text-sm text-accent hover:underline" to={`/chat/${found.conversation.id}`}>Open in chat</Link>}>
                <p className="line-clamp-4 whitespace-pre-wrap text-sm text-muted">{result.answer}</p>
              </Card>
              <Card title="Verification status"><VerificationBlock v={result.verification} /></Card>
              <Card title="Calculation">{result.calculation ? <CalculationBlock calc={result.calculation} /> : <p className="text-sm text-muted">No calculation was returned for this answer.</p>}</Card>
              <Card title="Evidence" subtitle={`${result.evidence.length} passage${result.evidence.length === 1 ? '' : 's'} from the backend`}>
                {result.evidence.length ? <div className="space-y-3">{result.evidence.map((e, i) => <EvidenceCard key={i} item={e} index={i} />)}</div> : <p className="text-sm text-muted">No evidence passages were returned. The answer can't be traced to a document from this response.</p>}
              </Card>
              {result.citations.length > 0 && <Card title="Citations"><div className="space-y-3">{result.citations.map((c, i) => <EvidenceCard key={i} item={c} />)}</div></Card>}
              <details className="card px-5 py-3">
                <summary className="cursor-pointer text-sm font-medium">Raw backend response</summary>
                <pre className="mt-3 max-h-96 overflow-auto rounded-lg bg-navy-950 p-3 text-xs text-slate-100">{JSON.stringify(result.raw, null, 2)}</pre>
              </details>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
