import { Link, useLocation } from 'react-router-dom';
import { ChevronRight } from 'lucide-react';

const LABELS: Record<string, string> = {
  documents: 'Documents',
  chat: 'AI Research Chat',
  analysis: 'Financial Analysis',
  comparison: 'Company Comparison',
  history: 'Research History',
  evidence: 'Evidence & Verification',
  settings: 'Settings',
};

export function Breadcrumbs() {
  const { pathname } = useLocation();
  const parts = pathname.split('/').filter(Boolean);
  const crumbs = [{ to: '/', label: 'Dashboard' }];
  let acc = '';
  parts.forEach((p, i) => {
    acc += '/' + p;
    const known = LABELS[p];
    const parent = parts[i - 1];
    const label = known ?? (parent === 'documents' ? 'Details' : parent === 'chat' ? 'Conversation' : 'Item');
    crumbs.push({ to: acc, label });
  });
  return (
    <nav aria-label="Breadcrumb" className="hidden min-w-0 items-center gap-1 text-sm text-muted md:flex">
      {crumbs.map((c, i) => (
        <span key={c.to} className="flex items-center gap-1">
          {i > 0 && <ChevronRight className="h-3.5 w-3.5" />}
          {i === crumbs.length - 1 ? (
            <span className="truncate font-medium text-ink" aria-current="page">{c.label}</span>
          ) : (
            <Link to={c.to} className="hover:text-ink">{c.label}</Link>
          )}
        </span>
      ))}
    </nav>
  );
}
