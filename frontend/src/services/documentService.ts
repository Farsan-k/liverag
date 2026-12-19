
import { api } from './api';
import {
  normalizeDocument,
  normalizeDocumentList,
  buildFinancialMetrics,
} from './normalize';
import type { DocumentRecord, ExtractedMetric } from '@/types';

export interface UploadMeta {
  company?: string;
  expectedCik?: string;
}

export interface FinancialDocumentStatus {
  financial_document_id: number;
  extraction_status?: string | null;
  metrics_extraction_status?: string | null;
  narrative_indexing_status?: string | null;
  document_id?: number | null;
}

export interface FinancialDocumentMetrics {
  financial_document_id: number;
  count: number;
  metrics: ExtractedMetric[];
}

export async function listFinancialDocuments(): Promise<DocumentRecord[]> {
  const { data } = await api.get('/financial-documents');
  return normalizeDocumentList(data);
}

export async function getFinancialDocument(
  id: string,
): Promise<DocumentRecord> {
  const { data } = await api.get(
    `/financial-documents/${encodeURIComponent(id)}`,
  );

  const record = normalizeDocument(data);

  if (!record) {
    throw new Error('The backend returned a financial document without an ID.');
  }

  return record;
}

export async function getFinancialDocumentStatus(
  id: string,
): Promise<FinancialDocumentStatus> {
  const { data } = await api.get(
    `/financial-documents/${encodeURIComponent(id)}/status`,
  );

  return data as FinancialDocumentStatus;
}

export async function getFinancialDocumentMetrics(
  id: string,
): Promise<FinancialDocumentMetrics> {
  const { data } = await api.get(
    `/financial-documents/${encodeURIComponent(id)}/metrics`,
  );

  const response = data as {
    financial_document_id: number;
    count: number;
    metrics: unknown[];
  };

  return {
    financial_document_id: response.financial_document_id,
    count: response.count,
    metrics: buildFinancialMetrics(response.metrics),
  };
}

export async function uploadFinancialDocument(
  file: File,
  meta: UploadMeta,
  onProgress?: (percent: number) => void,
): Promise<void> {
  const form = new FormData();

  form.append('file', file);

  if (meta.company?.trim()) {
    form.append('company', meta.company.trim());
  }

  if (meta.expectedCik?.trim()) {
    form.append('expected_cik', meta.expectedCik.trim());
  }

  await api.post('/financial-documents/upload', form, {
    timeout: 10 * 60_000,
    onUploadProgress: (event) => {
      if (event.total) {
        onProgress?.(
          Math.round((event.loaded / event.total) * 100),
        );
      }
    },
  });
}

export async function deleteFinancialDocument(id: string): Promise<void> {
  await api.delete(
    `/financial-documents/${encodeURIComponent(id)}`,
  );
}

/* General document endpoints remain separate. */

export async function listDocuments(): Promise<DocumentRecord[]> {
  const { data } = await api.get('/documents');
  return normalizeDocumentList(data);
}

export async function getDocument(id: string): Promise<DocumentRecord> {
  const { data } = await api.get(
    `/documents/${encodeURIComponent(id)}`,
  );

  const record =
    normalizeDocument(data) ??
    normalizeDocument((data as { document?: unknown })?.document);

  if (!record) {
    throw new Error('The backend returned a document without an ID.');
  }

  return record;
}

export async function updateDocument(
  id: string,
  body: { title?: string; source?: string; content?: string },
): Promise<void> {
  await api.put(`/documents/${encodeURIComponent(id)}`, body);
}

export async function deleteDocument(id: string): Promise<void> {
  await api.delete(`/documents/${encodeURIComponent(id)}`);
}
