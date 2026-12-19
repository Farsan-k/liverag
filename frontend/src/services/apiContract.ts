/**
 * Single source of truth for how this frontend talks to the FastAPI backend.
 *
 * The paths below are the endpoints you listed. The request FIELD NAMES marked
 * `verified: false` could not be confirmed from here (the backend schemas were
 * not available while building this UI). Open Settings → "API contract check":
 * it reads your backend's /openapi.json and tells you whether each field name
 * below matches. If one does not, change it here – nothing else needs editing.
 */
export interface ContractEntry {
  id: string;
  label: string;
  method: 'GET' | 'POST' | 'PUT' | 'DELETE';
  path: string;
  /** Request fields this frontend sends (JSON body keys or multipart form fields). */
  sends: string[];
  verified: boolean;
}

export const FIELDS = {
  uploadFile: 'file',
  uploadCompany: 'company_name',
  uploadFiscalYear: 'fiscal_year',
  uploadDocType: 'document_type',
  askQuestion: 'question',
  searchQuery: 'query',
  updateCompany: 'company_name',
  updateFiscalYear: 'fiscal_year',
  updateDocType: 'document_type',
} as const;

export const CONTRACT: ContractEntry[] = [
  { id: 'health', label: 'Health check', method: 'GET', path: '/', sends: [], verified: false },
  { id: 'listDocuments', label: 'List documents', method: 'GET', path: '/documents', sends: [], verified: false },
  { id: 'getDocument', label: 'Get document', method: 'GET', path: '/documents/{document_id}', sends: [], verified: false },
  { id: 'updateDocument', label: 'Update document', method: 'PUT', path: '/documents/{document_id}', sends: [FIELDS.updateCompany, FIELDS.updateFiscalYear, FIELDS.updateDocType], verified: false },
  { id: 'deleteDocument', label: 'Delete document', method: 'DELETE', path: '/documents/{document_id}', sends: [], verified: false },
  { id: 'upload', label: 'Upload financial PDF', method: 'POST', path: '/financial-documents/upload', sends: [FIELDS.uploadFile], verified: false },
  { id: 'search', label: 'Hybrid search', method: 'POST', path: '/search', sends: [FIELDS.searchQuery], verified: false },
  { id: 'ask', label: 'Ask a question', method: 'POST', path: '/ask', sends: [FIELDS.askQuestion], verified: false },
];
