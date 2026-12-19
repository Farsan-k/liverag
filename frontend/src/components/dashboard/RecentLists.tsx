import { Link } from 'react-router-dom';
import { FileText, MessageSquareText } from 'lucide-react';
import { useDocuments } from '@/context/DocumentsContext';
import { useResearch } from '@/context/ResearchContext';
import { Card } from '@/components/common/Card';
import { LinkButton } from '@/components/common/Button';
import { EmptyState, ErrorState, Skeleton } from '@/components/common/Feedback';
import { DocumentTable } from '@/components/documents/DocumentTable';
import { Badge } from '@/components/common/Badge';
import { formatDate, relativeTime, truncate } from '@/utils/format';

export function RecentDocuments() {
  const { documents, loading, error, refresh } = useDocuments();
  const recent = [...documents].sort((a, b) => (b.uploadedAt ?? '').localeCompare(a.uploadedAt ?? '')).slice(0, 5);
  return (
    <Card title="Recent documents" actions={<LinkButton to="/documents" size="sm">View all</LinkButton>} bodyClassName="p-0">
      {loading ? (
        <div className="space-y-2 p-5">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-10" />)}</div>
      ) : error && !documents.length ? (
        <ErrorState error={error} onRetry={() => void refresh()} title="Couldn't load documents" />
      ) : recent.length === 0 ? (
        <EmptyState icon={<FileText className="h-6 w-6" />} title="No documents yet" description="Upload an annual report or SEC filing to start extracting facts." action={<LinkButton to="/documents" variant="primary">Upload a document</LinkButton>} />
      ) : (
        <DocumentTable documents={recent} compact />
      )}
    </Card>
  );
}

export function RecentResearch() {
  const { history } = useResearch();
  const recent = history.slice(0, 5);
  return (
    <Card title="Recent AI research" subtitle="Saved in this browser" actions={<LinkButton to="/history" size="sm">View all</LinkButton>}>
      {recent.length === 0 ? (
        <EmptyState icon={<MessageSquareText className="h-6 w-6" />} title="No questions yet" description="Ask about revenue, margins or cash flow and your research will appear here." action={<LinkButton to="/chat" variant="primary">Ask AI</LinkButton>} />
      ) : (
        <ul className="divide-y divide-line">
          {recent.map((h) => (
            <li key={h.question.id} className="py-3 first:pt-0 last:pb-0">
              <Link to={`/chat/${h.conversationId}`} className="block hover:text-accent">
                <p className="truncate text-sm font-medium">{h.question.content}</p>
              </Link>
              <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-muted">
                <span title={formatDate(h.question.createdAt)}>{relativeTime(h.question.createdAt)}</span>
                {h.company && <Badge>{h.company}</Badge>}
                {h.status === 'failed' && <Badge tone="bad">Failed</Badge>}
                {h.status === 'pending' && <Badge tone="info">Pending</Badge>}
              </div>
              {h.answer?.result?.answer && <p className="mt-1.5 line-clamp-2 text-sm text-muted">{truncate(h.answer.result.answer.replace(/[#*`>|]/g, ''), 170)}</p>}
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
