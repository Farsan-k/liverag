import { CheckCircle2, Files, MessageSquareText, Sigma } from 'lucide-react';
import { useDocuments } from '@/context/DocumentsContext';
import { useResearch } from '@/context/ResearchContext';
import { KpiCard } from '@/components/common/Card';
import { Skeleton } from '@/components/common/Feedback';

export function OverviewCards() {
  const { documents, loading, error } = useDocuments();
  const { history } = useResearch();

  if (loading) return <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div>;

  const down = Boolean(error) && documents.length === 0;
  const processed = documents.filter((d) => d.status === 'completed').length;
  const processing = documents.filter((d) => d.status === 'processing' || d.status === 'uploaded').length;
  const withFacts = documents.filter((d) => d.metrics.length > 0);
  const facts = withFacts.reduce((n, d) => n + d.metrics.length, 0);

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
      <KpiCard label="Total documents" value={down ? 'Unavailable' : String(documents.length)} unavailable={down} icon={<Files className="h-4 w-4" />} hint={down ? 'Backend unreachable' : 'In your library'} />
      <KpiCard label="Processed documents" value={down ? 'Unavailable' : String(processed)} unavailable={down} icon={<CheckCircle2 className="h-4 w-4" />} hint={down ? 'Backend unreachable' : processing ? `${processing} still processing` : 'Ready to query'} />
      <KpiCard label="Extracted financial facts" value={withFacts.length ? String(facts) : 'Not available'} unavailable={!withFacts.length} icon={<Sigma className="h-4 w-4" />} hint={withFacts.length ? `From ${withFacts.length} document${withFacts.length > 1 ? 's' : ''}` : 'The documents list does not include fact counts'} />
      <KpiCard label="Research queries" value={String(history.length)} unavailable={false} icon={<MessageSquareText className="h-4 w-4" />} hint="Asked in this browser" />
    </div>
  );
}
