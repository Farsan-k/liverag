
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { FileText, RefreshCw, Search } from 'lucide-react';

import { useDocuments } from '@/context/DocumentsContext';
import { useNotify } from '@/context/NotificationContext';
import { toApiError } from '@/services/api';

import {
  deleteFinancialDocument,
  getFinancialDocument,
} from '@/services/documentService';

import type { DocumentRecord } from '@/types';

import { Button } from '@/components/common/Button';
import { Card, PageHeader } from '@/components/common/Card';
import { ConfirmDialog } from '@/components/common/Dialog';
import {
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/common/Feedback';
import { Select, Tabs, TextInput } from '@/components/common/Fields';

import { ContentSearch } from '@/components/documents/ContentSearch';
import { DocumentTable } from '@/components/documents/DocumentTable';
import { UploadDropzone } from '@/components/documents/UploadDropzone';

export default function Documents() {
  const { documents, loading, error, refresh } = useDocuments();
  const { notify } = useNotify();

  const [params, setParams] = useSearchParams();

  const tab =
    params.get('tab') === 'search' ? 'search' : 'library';

  const [filter, setFilter] = useState('');
  const [status, setStatus] = useState('all');

  const [toDelete, setToDelete] =
    useState<DocumentRecord | null>(null);

  const [deleting, setDeleting] = useState(false);

  const [refreshingId, setRefreshingId] =
    useState<string | null>(null);

  const [refreshingAll, setRefreshingAll] = useState(false);

  const visible = useMemo(() => {
    const term = filter.trim().toLowerCase();

    return [...documents]
      .filter((document) =>
        status === 'all' ? true : document.status === status,
      )
      .filter(
        (document) =>
          !term ||
          [
            document.name,
            document.company ?? '',
            document.fiscalYear ?? '',
            document.documentType ?? '',
          ]
            .join(' ')
            .toLowerCase()
            .includes(term),
      )
      .sort((a, b) =>
        (b.uploadedAt ?? '').localeCompare(a.uploadedAt ?? ''),
      );
  }, [documents, filter, status]);

  const confirmDelete = async () => {
    if (!toDelete) return;

    setDeleting(true);

    try {
      await deleteFinancialDocument(toDelete.id);

      notify({
        type: 'success',
        title: 'Document deleted',
        message: toDelete.name,
      });

      setToDelete(null);

      await refresh();
    } catch (e) {
      notify({
        type: 'error',
        title: 'Could not delete document',
        message: toApiError(e).message,
      });
    } finally {
      setDeleting(false);
    }
  };

  const refreshOne = async (document: DocumentRecord) => {
    setRefreshingId(document.id);

    try {
      const fresh = await getFinancialDocument(document.id);

      await refresh();

      notify({
        type: 'info',
        title: fresh.name,
        message: `Status: ${fresh.rawStatus ?? fresh.status}`,
      });
    } catch (e) {
      notify({
        type: 'error',
        title: 'Could not refresh status',
        message: toApiError(e).message,
      });
    } finally {
      setRefreshingId(null);
    }
  };

  const refreshAll = async () => {
    setRefreshingAll(true);

    try {
      await refresh();
    } finally {
      setRefreshingAll(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Documents"
        description="Upload filings, track processing and search what was extracted."
        actions={
          <Tabs
            value={tab}
            onChange={(value) =>
              setParams(
                value === 'search' ? { tab: 'search' } : {},
              )
            }
            items={[
              { value: 'library', label: 'Library' },
              { value: 'search', label: 'Search contents' },
            ]}
          />
        }
      />

      {tab === 'search' ? (
        <ContentSearch initialQuery={params.get('q') ?? ''} />
      ) : (
        <>
          <UploadDropzone />

          <Card
            title="Your documents"
            subtitle={
              documents.length
                ? `${visible.length} of ${documents.length} shown`
                : undefined
            }
            bodyClassName="p-0"
            actions={
              <>
                <div className="relative w-56">
                  <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />

                  <TextInput
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                    placeholder="Filter by name or company"
                    className="h-9 pl-9"
                    aria-label="Filter documents"
                  />
                </div>

                <div className="w-40">
                  <Select
                    aria-label="Filter by status"
                    value={status}
                    onChange={(e) => setStatus(e.target.value)}
                    className="h-9 py-1.5"
                  >
                    <option value="all">All statuses</option>
                    <option value="completed">Processed</option>
                    <option value="processing">Processing</option>
                    <option value="uploaded">Uploaded</option>
                    <option value="failed">Failed</option>
                  </Select>
                </div>

                <Button
                  size="sm"
                  onClick={() => void refreshAll()}
                  loading={refreshingAll}
                >
                  <RefreshCw
                    className={
                      refreshingAll
                        ? 'h-4 w-4 animate-spin'
                        : 'h-4 w-4'
                    }
                  />
                  Refresh
                </Button>
              </>
            }
          >
            {loading ? (
              <div className="space-y-2 p-5">
                {[0, 1, 2, 3].map((i) => (
                  <Skeleton key={i} className="h-11" />
                ))}
              </div>
            ) : error && documents.length === 0 ? (
              <ErrorState
                error={error}
                onRetry={() => void refresh()}
                title="Couldn't load your documents"
              />
            ) : documents.length === 0 ? (
              <EmptyState
                icon={<FileText className="h-6 w-6" />}
                title="No documents yet"
                description="Drop a PDF into the upload area above. Processing runs in the background, so you can keep working."
              />
            ) : visible.length === 0 ? (
              <EmptyState
                icon={<Search className="h-6 w-6" />}
                title="No documents match"
                description="Clear the filter or choose a different status."
                action={
                  <Button
                    onClick={() => {
                      setFilter('');
                      setStatus('all');
                    }}
                  >
                    Clear filters
                  </Button>
                }
              />
            ) : (
              <DocumentTable
                documents={visible}
                onDelete={setToDelete}
                onRefresh={refreshOne}
                refreshingId={refreshingId}
              />
            )}
          </Card>
        </>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete this document?"
        confirmLabel="Delete document"
        loading={deleting}
        onCancel={() => setToDelete(null)}
        onConfirm={confirmDelete}
        message={
          <>
            “{toDelete?.name}” will be removed from the backend.
            Facts and answers that relied on it may change.
            This can't be undone.
          </>
        }
      />
    </div>
  );
}
