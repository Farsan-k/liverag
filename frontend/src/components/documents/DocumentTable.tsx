import { Link } from 'react-router-dom';
import { ExternalLink, Eye, FileText, RefreshCw, Trash2 } from 'lucide-react';
import type { DocumentRecord } from '@/types';
import { formatDate } from '@/utils/format';
import { useSettings } from '@/context/SettingsContext';
import { DocStatusBadge } from '@/components/common/Badge';
import { IconButton } from '@/components/common/Button';
import { cn } from '@/utils/cn';

interface Props {
  documents: DocumentRecord[];
  onDelete?: (d: DocumentRecord) => void;
  onRefresh?: (d: DocumentRecord) => void;
  refreshingId?: string | null;
  compact?: boolean;
}

export function DocumentTable({ documents, onDelete, onRefresh, refreshingId, compact }: Props) {
  const { density } = useSettings();
  const pad = density === 'compact' || compact ? 'py-2' : 'py-3.5';
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[820px] text-left">
        <thead className="border-b border-line">
          <tr>
            <th className="th">Document</th>
            <th className="th">Company</th>
            <th className="th">Type</th>
            <th className="th">Fiscal year</th>
            <th className="th">Uploaded</th>
            <th className="th">Status</th>
            <th className="th text-right">Actions</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {documents.map((d) => (
            <tr key={d.id} className="hover:bg-surface-2/60">
              <td className={cn('td', pad)}>
                <Link to={`/documents/${encodeURIComponent(d.id)}`} className="flex max-w-[22rem] items-center gap-2.5 font-medium hover:text-accent">
                  <FileText className="h-4 w-4 shrink-0 text-muted" />
                  <span className="truncate">{d.name}</span>
                </Link>
              </td>
              <td className={cn('td', pad)}>{d.company ?? <span className="text-muted">—</span>}</td>
              <td className={cn('td', pad)}>{d.documentType ?? <span className="text-muted">—</span>}</td>
              <td className={cn('td tnum', pad)}>{d.fiscalYear ?? <span className="text-muted">—</span>}</td>
              <td className={cn('td whitespace-nowrap', pad)}>{formatDate(d.uploadedAt)}</td>
              <td className={cn('td', pad)}><DocStatusBadge status={d.status} raw={d.rawStatus} /></td>
              <td className={cn('td', pad)}>
                <div className="flex justify-end gap-0.5">
                  <Link to={`/documents/${encodeURIComponent(d.id)}`} aria-label="View details" title="View details" className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted hover:bg-surface-2 hover:text-ink">
                    <Eye className="h-4 w-4" />
                  </Link>
                  {d.fileUrl ? (
                    <a href={d.fileUrl} target="_blank" rel="noreferrer noopener" aria-label="Open document" title="Open document" className="inline-flex h-9 w-9 items-center justify-center rounded-lg text-muted hover:bg-surface-2 hover:text-ink">
                      <ExternalLink className="h-4 w-4" />
                    </a>
                  ) : (
                    <IconButton label="The backend did not return a file link for this document" disabled>
                      <ExternalLink className="h-4 w-4" />
                    </IconButton>
                  )}
                  {onRefresh && (
                    <IconButton label="Refresh status" onClick={() => onRefresh(d)}>
                      <RefreshCw className={cn('h-4 w-4', refreshingId === d.id && 'animate-spin')} />
                    </IconButton>
                  )}
                  {onDelete && (
                    <IconButton label="Delete document" className="hover:text-bad" onClick={() => onDelete(d)}>
                      <Trash2 className="h-4 w-4" />
                    </IconButton>
                  )}
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
