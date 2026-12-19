import { Link } from 'react-router-dom';
import { BarChart3, GitCompareArrows, MessageSquareText, UploadCloud } from 'lucide-react';

const ACTIONS = [
  { to: '/documents', label: 'Upload document', hint: 'Add a PDF filing', icon: UploadCloud },
  { to: '/chat', label: 'Ask AI', hint: 'Question your filings', icon: MessageSquareText },
  { to: '/analysis', label: 'Financial analysis', hint: 'Metrics and trends', icon: BarChart3 },
  { to: '/comparison', label: 'Compare companies', hint: 'Side by side', icon: GitCompareArrows },
];

export function QuickActions() {
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
      {ACTIONS.map(({ to, label, hint, icon: Icon }) => (
        <Link key={to} to={to} className="group flex items-center gap-3 rounded-xl border border-line bg-surface p-4 transition-colors hover:border-accent/60 hover:bg-accent-soft">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-navy-800 text-white"><Icon className="h-5 w-5" /></span>
          <span className="min-w-0">
            <span className="block truncate text-sm font-semibold">{label}</span>
            <span className="block truncate text-xs text-muted">{hint}</span>
          </span>
        </Link>
      ))}
    </div>
  );
}
