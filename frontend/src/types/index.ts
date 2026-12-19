
export type DocStatus = 'uploaded' | 'processing' | 'completed' | 'failed' | 'unknown';

export type StageKey = 'uploaded' | 'processing' | 'text' | 'facts' | 'embedding' | 'indexing';
export type StageState = 'done' | 'active' | 'failed' | 'unconfirmed';

export interface StageReport {
  key: StageKey;
  label: string;
  state: StageState;
}

export interface ExtractedMetric {
  metric: string;
  value?: string | number;
  period?: string;
  unit?: string;
  currency?: string;
  page?: number | string;
  fiscalYear?: string;
  fiscalPeriod?: string;
  periodScope?: string;
  confidence?: number;
}

export interface DocumentRecord {
  id: string;
  name: string;
  company?: string;
  documentType?: string;
  fiscalYear?: string;
  uploadedAt?: string;
  status: DocStatus;
  rawStatus?: string;
  error?: string;
  fileUrl?: string;
  stages: StageReport[];
  metrics: ExtractedMetric[];
  raw: Record<string, unknown>;

  // Financial document metadata
  expectedCik?: string;
  linkedDocumentId?: string;
  metricsExtractionStatus?: string;
  narrativeIndexingStatus?: string;
}

export interface EvidenceItem {
  documentName?: string;
  documentId?: string;
  company?: string;
  metric?: string;
  value?: string | number;
  period?: string;
  currency?: string;
  unit?: string;
  page?: number | string;
  text?: string;
  source?: string;
  score?: number;
}

export interface CalculationInfo {
  summary?: string;
  formula?: string;
  inputs: { label: string; value: string }[];
  result?: string;
}

export type VerificationStatus = 'verified' | 'failed' | 'pending' | 'not_available';

export interface VerificationInfo {
  status: VerificationStatus;
  message?: string;
}

export interface AskResult {
  answer: string;
  analysis?: string;
  calculation?: CalculationInfo;
  evidence: EvidenceItem[];
  citations: EvidenceItem[];
  verification: VerificationInfo;
  raw: unknown;
}

export interface SearchHit {
  id: string;
  title: string;
  text: string;
  documentName?: string;
  page?: number | string;
  score?: number;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  createdAt: string;
  status: 'pending' | 'done' | 'error';
  result?: AskResult;
  error?: string;
  question?: string;
}

export interface Conversation {
  id: string;
  title: string;
  createdAt: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface AppNotification {
  id: string;
  type: 'success' | 'error' | 'info' | 'warning';
  title: string;
  message?: string;
  createdAt: string;
  read: boolean;
}
