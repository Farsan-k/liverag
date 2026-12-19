
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react';

import type { ApiError } from '@/services/api';
import { toApiError } from '@/services/api';
import { listFinancialDocuments } from '@/services/documentService';
import type { DocumentRecord } from '@/types';

interface Ctx {
  documents: DocumentRecord[];
  loading: boolean;
  error: ApiError | null;
  loadedOnce: boolean;
  refresh: () => Promise<void>;
}

const DocumentsContext = createContext<Ctx | null>(null);

const POLL_MS = 5000;

export function DocumentsProvider({
  children,
}: {
  children: ReactNode;
}) {
  const [documents, setDocuments] = useState<DocumentRecord[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<ApiError | null>(null);
  const [loadedOnce, setLoadedOnce] = useState(false);

  const inFlight = useRef(false);

  const refresh = useCallback(async () => {
    if (inFlight.current) return;

    inFlight.current = true;

    try {
      const result = await listFinancialDocuments();

      setDocuments(result);
      setError(null);
    } catch (e) {
      setError(toApiError(e));
    } finally {
      inFlight.current = false;
      setLoading(false);
      setLoadedOnce(true);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  // Financial document processing happens in the background.
  // Poll while at least one document is still processing.
  const busy = documents.some(
    (document) =>
      document.status === 'processing' ||
      document.status === 'uploaded',
  );

  useEffect(() => {
    if (!busy) return;

    const timer = window.setInterval(() => {
      void refresh();
    }, POLL_MS);

    return () => window.clearInterval(timer);
  }, [busy, refresh]);

  const value = useMemo(
    () => ({
      documents,
      loading,
      error,
      loadedOnce,
      refresh,
    }),
    [documents, loading, error, loadedOnce, refresh],
  );

  return (
    <DocumentsContext.Provider value={value}>
      {children}
    </DocumentsContext.Provider>
  );
}

export function useDocuments(): Ctx {
  const context = useContext(DocumentsContext);

  if (!context) {
    throw new Error(
      'useDocuments must be used inside DocumentsProvider',
    );
  }

  return context;
}
