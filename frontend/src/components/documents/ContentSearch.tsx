import { useEffect, useState } from 'react';
import { Search, TextSearch } from 'lucide-react';
import { toApiError } from '@/services/api';
import { searchContent } from '@/services/researchService';
import type { SearchHit } from '@/types';
import { Button } from '@/components/common/Button';
import { Card } from '@/components/common/Card';
import { EmptyState, ErrorState, Skeleton } from '@/components/common/Feedback';
import { TextInput } from '@/components/common/Fields';
import { Badge } from '@/components/common/Badge';

export function ContentSearch({ initialQuery = '' }: { initialQuery?: string }) {
  const [q, setQ] = useState(initialQuery);
  const [hits, setHits] = useState<SearchHit[] | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<Error | null>(null);

  const run = async (query: string) => {
    if (!query.trim()) return;
    setLoading(true);
    setError(null);
    try {
      setHits(await searchContent(query.trim()));
    } catch (e) {
      setError(toApiError(e));
      setHits(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (initialQuery) {
      setQ(initialQuery);
      void run(initialQuery);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialQuery]);

  return (
    <Card title="Search document contents" subtitle="Hybrid retrieval across everything you've uploaded.">
      <form
        className="flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          void run(q);
        }}
      >
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <TextInput value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. goodwill impairment, segment revenue" className="pl-9" aria-label="Search query" />
        </div>
        <Button type="submit" variant="primary" loading={loading} disabled={!q.trim()}>Search</Button>
      </form>

      <div className="mt-4">
        {loading && <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-20" />)}</div>}
        {error && !loading && <ErrorState error={error} onRetry={() => void run(q)} title="Search failed" />}
        {!loading && !error && hits === null && <EmptyState icon={<TextSearch className="h-6 w-6" />} title="Search your filings" description="Results show the passages that best match, with their source document and page when the backend provides them." />}
        {!loading && !error && hits?.length === 0 && <EmptyState icon={<Search className="h-6 w-6" />} title="No matches" description="Try different words, or check that the documents have finished processing." />}
        {!loading && hits && hits.length > 0 && (
          <ul className="space-y-3">
            {hits.map((h) => (
              <li key={h.id} className="rounded-xl border border-line p-4">
                <div className="flex flex-wrap items-center gap-2">
                  <p className="text-sm font-medium">{h.title}</p>
                  {h.page !== undefined && <Badge>Page {h.page}</Badge>}
                  {h.score !== undefined && <Badge tone="info">Score {h.score.toFixed(2)}</Badge>}
                </div>
                <p className="mt-2 whitespace-pre-wrap break-words text-sm text-muted">{h.text}</p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
