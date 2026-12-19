
import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  ArrowLeft,
  ExternalLink,
  FileX,
  RefreshCw,
  Trash2,
} from 'lucide-react';

import { useDocuments } from '@/context/DocumentsContext';
import { useNotify } from '@/context/NotificationContext';
import { toApiError, type ApiError } from '@/services/api';

import {
  deleteFinancialDocument,
  getFinancialDocument,
  getFinancialDocumentMetrics,
} from '@/services/documentService';

import type { DocumentRecord } from '@/types';

import { Button } from '@/components/common/Button';
import { Card, PageHeader } from '@/components/common/Card';
import { DocStatusBadge } from '@/components/common/Badge';
import { ConfirmDialog } from '@/components/common/Dialog';
import {
  Banner,
  EmptyState,
  ErrorState,
  Skeleton,
} from '@/components/common/Feedback';

import { ProcessingStages } from '@/components/documents/ProcessingStages';
import { formatDateTime } from '@/utils/format';

function Meta({
  label,
  value,
}: {
  label: string;
  value?: string;
}) {
  return (
    <div>
      <dt className="text-xs text-muted">{label}</dt>
      <dd className="mt-0.5 break-words text-sm font-medium">
        {value ?? (
          <span className="font-normal text-muted">
            Not provided
          </span>
        )}
      </dd>
    </div>
  );
}

export default function DocumentDetails() {
  const { documentId = '' } = useParams();
  const nav = useNavigate();

  const { refresh: refreshList } = useDocuments();
  const { notify } = useNotify();

  const [doc, setDoc] = useState<DocumentRecord | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const [confirm, setConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);

  const load = useCallback(
    async (quiet = false) => {
      if (!quiet) setRefreshing(true);

      try {
        const document = await getFinancialDocument(documentId);

        let metrics = document.metrics;

        try {
          const response = await getFinancialDocumentMetrics(documentId);
          metrics = response.metrics;
        } catch {
          // Keep the document details visible if metrics are not available.
        }

        setDoc({
          ...document,
          metrics,
        });

        setError(null);
      } catch (e) {
        setError(toApiError(e));
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [documentId],
  );

  useEffect(() => {
    setLoading(true);
    void load(true);
  }, [load]);

  const inProgress =
    doc?.status === 'processing' ||
    doc?.status === 'uploaded';

  useEffect(() => {
    if (!inProgress) return;

    const timer = window.setInterval(() => {
      void load(true);
    }, 5000);

    return () => window.clearInterval(timer);
  }, [inProgress, load]);

  const onDelete = async () => {
    if (!doc) return;

    setDeleting(true);

    try {
      await deleteFinancialDocument(doc.id);

      notify({
        type: 'success',
        title: 'Document deleted',
        message: doc.name,
      });

      await refreshList();
      nav('/documents');
    } catch (e) {
      notify({
        type: 'error',
        title: 'Could not delete document',
        message: toApiError(e).message,
      });

      setDeleting(false);
    }
  };

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-72" />
        <Skeleton className="h-40" />
        <Skeleton className="h-64" />
      </div>
    );
  }

  if (error && !doc) {
    const notFound = error.status === 404;

    return (
      <Card>
        {notFound ? (
          <EmptyState
            icon={<FileX className="h-6 w-6" />}
            title="Document not found"
            description="It may have been deleted."
            action={
              <Button onClick={() => nav('/documents')}>
                Back to documents
              </Button>
            }
          />
        ) : (
          <ErrorState
            error={error}
            onRetry={() => void load()}
            title="Couldn't load this document"
          />
        )}
      </Card>
    );
  }

  if (!doc) return null;

  const extra = Object.entries(doc.raw).filter(
    ([, value]) =>
      typeof value !== 'object' || value === null,
  ).slice(0, 40);

  return (
    <div className="space-y-6">
      <Link
        to="/documents"
        className="inline-flex items-center gap-1.5 text-sm text-muted hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" />
        Documents
      </Link>

      <PageHeader
        title={doc.name}
        description={
          [
            doc.company,
            doc.documentType,
            doc.fiscalYear &&
              `FY${doc.fiscalYear.replace(/^FY/i, '')}`,
          ]
            .filter(Boolean)
            .join(' · ') || undefined
        }
        actions={
          <>
            <DocStatusBadge
              status={doc.status}
              raw={doc.rawStatus}
            />

            <Button
              size="sm"
              onClick={() => void load()}
              loading={refreshing}
            >
              <RefreshCw className="h-4 w-4" />
              Refresh status
            </Button>

            {doc.fileUrl ? (
              <a
                className="inline-flex h-8 items-center gap-2 rounded-lg border border-line px-3 text-sm font-medium hover:bg-surface-2"
                href={doc.fileUrl}
                target="_blank"
                rel="noreferrer noopener"
              >
                <ExternalLink className="h-4 w-4" />
                Open
              </a>
            ) : (
              <Button
                size="sm"
                disabled
                title="The backend did not return a file link"
              >
                <ExternalLink className="h-4 w-4" />
                Open
              </Button>
            )}

            <Button
              size="sm"
              variant="danger"
              onClick={() => setConfirm(true)}
            >
              <Trash2 className="h-4 w-4" />
              Delete
            </Button>
          </>
        }
      />

      {error && (
        <Banner tone="warn">
          Couldn't refresh from the backend: {error.message}.
          Showing the last data received.
        </Banner>
      )}

      {doc.status === 'failed' && (
        <Banner tone="bad">
          <p className="font-medium">Processing failed</p>
          <p className="mt-0.5 break-words text-muted">
            {doc.error ??
              'The backend marked this document as failed but gave no reason.'}
          </p>
        </Banner>
      )}

      {doc.status !== 'failed' && doc.error && (
        <Banner tone="warn">
          <p className="font-medium">
            The backend reported a problem
          </p>
          <p className="mt-0.5 break-words text-muted">
            {doc.error}
          </p>
        </Banner>
      )}

      <div className="grid gap-6 lg:grid-cols-[1fr_20rem]">
        <div className="space-y-6">
          <Card title="Document information">
            <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-3">
              <Meta label="File name" value={doc.name} />
              <Meta label="Financial document ID" value={doc.id} />

              <Meta
                label="Linked document ID"
                value={doc.linkedDocumentId}
              />

              <Meta
                label="Uploaded"
                value={
                  doc.uploadedAt
                    ? formatDateTime(doc.uploadedAt)
                    : undefined
                }
              />

              <Meta label="Company" value={doc.company} />

              <Meta
                label="Expected CIK"
                value={doc.expectedCik}
              />

              <Meta
                label="File type"
                value={doc.documentType}
              />
            </dl>
          </Card>

          <Card
            title="Financial metrics extracted"
            subtitle={
              doc.metrics.length
                ? `${doc.metrics.length} reported by the backend`
                : undefined
            }
            bodyClassName="p-0"
          >
            {doc.metrics.length === 0 ? (
              <EmptyState
                icon={<FileX className="h-6 w-6" />}
                title="No extracted metrics to show"
                description={
                  doc.status === 'completed'
                    ? 'The backend did not return extracted metrics for this document.'
                    : 'Metrics appear here once the backend reports them.'
                }
              />
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[520px]">
                  <thead className="border-b border-line">
                    <tr>
                      <th className="th">Metric</th>
                      <th className="th text-right">Value</th>
                      <th className="th">Period</th>
                      <th className="th">Page</th>
                    </tr>
                  </thead>

                  <tbody className="divide-y divide-line">
                    {doc.metrics.map((metric, index) => (
                      <tr key={index}>
                        <td className="td">{metric.metric}</td>

                        <td className="td tnum text-right font-mono">
                          {metric.value !== undefined
                            ? `${metric.currency ?? ''} ${metric.value} ${metric.unit ?? ''}`.trim()
                            : '—'}
                        </td>

                        <td className="td">
                          {metric.period ?? '—'}
                        </td>

                        <td className="td">
                          {metric.page ?? '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </Card>

          <Card
            title="Extraction results"
            subtitle="Fields the backend returned for this document"
          >
            {extra.length === 0 ? (
              <p className="text-sm text-muted">
                No additional fields were returned.
              </p>
            ) : (
              <dl className="grid grid-cols-1 gap-x-6 gap-y-3 sm:grid-cols-2">
                {extra.map(([key, value]) => (
                  <div key={key} className="min-w-0">
                    <dt className="text-xs text-muted">{key}</dt>
                    <dd className="break-words font-mono text-sm">
                      {String(value)}
                    </dd>
                  </div>
                ))}
              </dl>
            )}
          </Card>
        </div>

        <Card
          title="Processing stages"
          subtitle="A stage is only marked done when the backend confirms it."
          className="self-start"
        >
          <ProcessingStages stages={doc.stages} />

          {inProgress && (
            <p className="mt-4 text-xs text-muted">
              Checking again every few seconds…
            </p>
          )}
        </Card>
      </div>

      <ConfirmDialog
        open={confirm}
        title="Delete this document?"
        confirmLabel="Delete document"
        loading={deleting}
        onCancel={() => setConfirm(false)}
        onConfirm={onDelete}
        message={
          <>
            “{doc.name}” will be removed from the backend.
            This can't be undone.
          </>
        }
      />
    </div>
  );
}
