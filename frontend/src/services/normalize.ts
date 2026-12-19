
import type {
  AskResult,
  CalculationInfo,
  DocStatus,
  DocumentRecord,
  EvidenceItem,
  ExtractedMetric,
  SearchHit,
  StageKey,
  StageReport,
  StageState,
  VerificationInfo,
} from '@/types';

type Rec = Record<string, unknown>;

export const isRecord = (v: unknown): v is Rec =>
  typeof v === 'object' && v !== null && !Array.isArray(v);

export function pick(obj: Rec, keys: string[]): unknown {
  for (const k of keys) {
    const v = obj[k];
    if (v !== undefined && v !== null && v !== '') return v;
  }
  return undefined;
}

export function str(v: unknown): string | undefined {
  if (v === undefined || v === null) return undefined;
  if (typeof v === 'string') return v;
  if (typeof v === 'number' || typeof v === 'boolean') return String(v);
  return undefined;
}

function num(v: unknown): number | undefined {
  const n = typeof v === 'number' ? v : typeof v === 'string' ? Number(v) : NaN;
  return Number.isFinite(n) ? n : undefined;
}

function scalar(v: unknown): string | number | undefined {
  if (typeof v === 'number' || typeof v === 'string') return v;
  return undefined;
}

export function toArray(data: unknown, wrapperKeys: string[]): unknown[] {
  if (Array.isArray(data)) return data;

  if (isRecord(data)) {
    for (const k of wrapperKeys) {
      if (Array.isArray(data[k])) return data[k] as unknown[];
    }
  }

  return [];
}

/* ------------------------------ documents ------------------------------ */

const DONE = [
  'completed',
  'complete',
  'processed',
  'done',
  'success',
  'succeeded',
  'indexed',
  'ready',
  'finished',
];

const FAILED = ['failed', 'error', 'errored', 'failure'];

const RUNNING = [
  'processing',
  'in_progress',
  'in-progress',
  'running',
  'pending',
  'queued',
  'extracting',
  'embedding',
  'indexing',
  'started',
  'parsing',
];

const UPLOADED = ['uploaded', 'received', 'created', 'new'];

export function mapStatus(raw?: string): DocStatus {
  if (!raw) return 'unknown';

  const s = raw.toLowerCase().trim();

  if (DONE.includes(s)) return 'completed';
  if (FAILED.includes(s)) return 'failed';
  if (RUNNING.includes(s)) return 'processing';
  if (UPLOADED.includes(s)) return 'uploaded';

  return 'unknown';
}

function mapFinancialStatus(
  metricsStatus?: string,
  narrativeStatus?: string,
  fallback?: string,
): DocStatus {
  const metrics = mapStatus(metricsStatus);
  const narrative = mapStatus(narrativeStatus);

  if (metrics === 'failed' || narrative === 'failed') return 'failed';

  if (metrics === 'processing' || narrative === 'processing') {
    return 'processing';
  }

  if (metrics === 'uploaded' || narrative === 'uploaded') {
    return 'uploaded';
  }

  if (
    metricsStatus &&
    narrativeStatus &&
    metrics === 'completed' &&
    narrative === 'completed'
  ) {
    return 'completed';
  }

  return mapStatus(fallback);
}

export const STAGES: {
  key: StageKey;
  label: string;
  match: RegExp;
}[] = [
  { key: 'uploaded', label: 'Uploaded', match: /upload/i },
  {
    key: 'processing',
    label: 'Document processing',
    match: /document.?processing|parsing|^processing$/i,
  },
  { key: 'text', label: 'Text extraction', match: /text|ocr/i },
  { key: 'facts', label: 'Financial fact extraction', match: /fact|financial/i },
  { key: 'embedding', label: 'Embedding generation', match: /embed|vector/i },
  { key: 'indexing', label: 'Indexing completed', match: /index/i },
];

function stageStateFrom(v: unknown): StageState | undefined {
  if (typeof v === 'boolean') return v ? 'done' : 'unconfirmed';

  const s = str(v)?.toLowerCase();
  if (!s) return undefined;

  if (DONE.includes(s)) return 'done';
  if (FAILED.includes(s)) return 'failed';
  if (RUNNING.includes(s)) return 'active';

  return 'unconfirmed';
}

function buildStages(
  reported: unknown,
  overall: DocStatus,
): StageReport[] {
  const entries: { name: string; state?: StageState }[] = [];

  if (Array.isArray(reported)) {
    for (const r of reported) {
      if (isRecord(r)) {
        const name =
          str(pick(r, ['name', 'stage', 'key', 'label', 'step'])) ?? '';

        entries.push({
          name,
          state: stageStateFrom(
            pick(r, ['status', 'state', 'completed', 'done']),
          ),
        });
      } else if (typeof r === 'string') {
        entries.push({ name: r, state: 'done' });
      }
    }
  } else if (isRecord(reported)) {
    for (const [name, v] of Object.entries(reported)) {
      entries.push({
        name,
        state: stageStateFrom(
          isRecord(v)
            ? pick(v, ['status', 'state', 'completed', 'done'])
            : v,
        ),
      });
    }
  }

  return STAGES.map(({ key, label, match }) => {
    const found = entries.find((e) => e.name && match.test(e.name));

    let state: StageState = 'unconfirmed';

    if (found?.state) {
      state = found.state;
    } else if (key === 'uploaded') {
      state = 'done';
    } else if (!entries.length && overall === 'completed') {
      state = 'done';
    }

    return { key, label, state };
  });
}

function buildFinancialStages(
  metricsStatus?: string,
  narrativeStatus?: string,
): StageReport[] {
  const metrics = mapStatus(metricsStatus);
  const narrative = mapStatus(narrativeStatus);

  return STAGES.map(({ key, label }) => {
    let state: StageState = 'unconfirmed';

    if (key === 'uploaded') {
      state = 'done';
    } else if (key === 'facts') {
      if (metrics === 'completed') state = 'done';
      else if (metrics === 'failed') state = 'failed';
      else if (metrics === 'processing') state = 'active';
      else if (metrics === 'uploaded') state = 'unconfirmed';
    } else if (key === 'indexing') {
      if (narrative === 'completed') state = 'done';
      else if (narrative === 'failed') state = 'failed';
      else if (narrative === 'processing') state = 'active';
      else if (narrative === 'uploaded') state = 'unconfirmed';
    }

    return { key, label, state };
  });
}


function buildMetrics(v: unknown): ExtractedMetric[] {
  const list: unknown[] = Array.isArray(v)
    ? v
    : isRecord(v)
      ? Object.entries(v).map(([metric, value]) =>
          isRecord(value) ? { metric, ...value } : { metric, value },
        )
      : [];

  const out: ExtractedMetric[] = [];

  for (const m of list) {
    if (!isRecord(m)) continue;

    const provenance = isRecord(m.provenance) ? m.provenance : {};

    const metric = str(
      pick(m, ['metric', 'metric_name', 'name', 'label', 'field', 'fact']),
    );

    if (!metric) continue;

    out.push({
      metric,
      value: scalar(pick(m, ['value', 'extracted_value', 'amount'])),
      period: str(
        pick(m, ['period', 'fiscal_year', 'year', 'fiscal_period']),
      ),
      unit: str(pick(m, ['unit', 'units'])),
      currency: str(pick(m, ['currency'])),
      page: scalar(
        pick(m, ['page', 'page_number', 'page_no']) ??
          pick(provenance, ['page_number', 'page', 'page_no']),
      ),
      fiscalYear: str(pick(m, ['fiscal_year', 'fiscalYear'])),
      fiscalPeriod: str(pick(m, ['fiscal_period', 'fiscalPeriod'])),
      periodScope: str(pick(m, ['period_scope', 'periodScope'])),
      confidence: num(pick(m, ['confidence'])),
    });
  }

  return out;
}


export function buildFinancialMetrics(data: unknown): ExtractedMetric[] {
  return buildMetrics(data);
}

export function normalizeDocument(raw: unknown): DocumentRecord | null {
  if (!isRecord(raw)) return null;

  const id = str(pick(raw, ['id', 'document_id', 'doc_id', '_id', 'uuid']));
  if (!id) return null;

  const metricsStatus = str(
    pick(raw, ['metrics_extraction_status']),
  );

  const narrativeStatus = str(
    pick(raw, ['narrative_indexing_status']),
  );

  const isFinancialDocument =
    metricsStatus !== undefined ||
    narrativeStatus !== undefined ||
    raw.original_filename !== undefined;

  const fallbackStatus = str(
    pick(raw, ['status', 'processing_status', 'state', 'extraction_status']),
  );

  const status = isFinancialDocument
    ? mapFinancialStatus(metricsStatus, narrativeStatus, fallbackStatus)
    : mapStatus(fallbackStatus);

  const rawStatus = isFinancialDocument
    ? `Metrics: ${metricsStatus ?? 'unknown'} | Narrative: ${
        narrativeStatus ?? 'unknown'
      }`
    : fallbackStatus;

  const metrics = buildMetrics(
    pick(raw, [
      'metrics',
      'financial_metrics',
      'financial_facts',
      'facts',
      'extracted_metrics',
    ]),
  );

  return {
    id,
    name:
      str(
        pick(raw, [
          'filename',
          'file_name',
          'original_filename',
          'name',
          'title',
        ]),
      ) ?? `Document ${id}`,

    company: str(pick(raw, ['company', 'company_name', 'ticker'])),

    documentType: str(
      pick(raw, ['document_type', 'doc_type', 'filing_type', 'type', 'file_type']),
    ),

    fiscalYear: str(
      pick(raw, ['fiscal_year', 'fiscalYear', 'year', 'period']),
    ),

    uploadedAt: str(
      pick(raw, [
        'uploaded_at',
        'created_at',
        'upload_date',
        'createdAt',
        'timestamp',
      ]),
    ),

    status,
    rawStatus,

    error: str(
      pick(raw, [
        'error',
        'error_message',
        'processing_error',
        'failure_reason',
      ]),
    ),

    fileUrl: (() => {
      const u = str(pick(raw, ['file_url', 'download_url', 'url']));
      return u && /^https?:\/\//i.test(u) ? u : undefined;
    })(),

    stages: isFinancialDocument
      ? buildFinancialStages(metricsStatus, narrativeStatus)
      : buildStages(
          pick(raw, ['stages', 'processing_stages', 'pipeline', 'steps']),
          status,
        ),

    metrics,

    expectedCik: str(pick(raw, ['expected_cik', 'expectedCik'])),

    linkedDocumentId: str(
      pick(raw, ['document_id', 'linked_document_id']),
    ),

    metricsExtractionStatus: metricsStatus,
    narrativeIndexingStatus: narrativeStatus,

    raw,
  };
}

export function normalizeDocumentList(data: unknown): DocumentRecord[] {
  return toArray(data, [
    'financial_documents',
    'Documents',
    'documents',
    'items',
    'data',
    'results',
  ])
    .map(normalizeDocument)
    .filter((d): d is DocumentRecord => d !== null);
}

/* ---------------------------- ask / evidence ---------------------------- */

export function normalizeEvidenceItem(v: unknown): EvidenceItem | null {
  if (typeof v === 'string') {
    return v.trim() ? { text: v } : null;
  }

  if (!isRecord(v)) return null;

  const nested = isRecord(v.metadata) ? v.metadata : {};
  const get = (keys: string[]) => pick(v, keys) ?? pick(nested, keys);

  const item: EvidenceItem = {
    documentName: str(
      get([
        'document_name',
        'filename',
        'file_name',
        'source_document',
        'document',
        'file',
        'title',
      ]),
    ),
    documentId: str(get(['document_id', 'doc_id'])),
    company: str(get(['company', 'company_name'])),
    metric: str(get(['metric', 'metric_name', 'name', 'field', 'label'])),
    value: scalar(get(['value', 'extracted_value', 'amount'])),
    period: str(get(['period', 'fiscal_year', 'year', 'fiscal_period'])),
    currency: str(get(['currency'])),
    unit: str(get(['unit', 'units'])),
    page: scalar(get(['page', 'page_number', 'page_no'])),
    text: str(
      get([
        'text',
        'content',
        'snippet',
        'evidence',
        'quote',
        'chunk',
        'chunk_text',
      ]),
    ),
    source: str(get(['source', 'section', 'source_info', 'url'])),
    score: num(get(['score', 'relevance', 'similarity'])),
  };

  return Object.values(item).some((x) => x !== undefined) ? item : null;
}

function evidenceList(v: unknown): EvidenceItem[] {
  const arr = Array.isArray(v) ? v : v === undefined ? [] : [v];

  return arr
    .map(normalizeEvidenceItem)
    .filter((x): x is EvidenceItem => x !== null);
}

function normalizeCalculation(
  v: unknown,
): CalculationInfo | undefined {
  if (v === undefined || v === null) return undefined;

  if (typeof v === 'string') {
    return v.trim() ? { summary: v, inputs: [] } : undefined;
  }

  if (typeof v === 'number') {
    return { result: String(v), inputs: [] };
  }

  if (Array.isArray(v)) {
    const first = v
      .map(normalizeCalculation)
      .filter(Boolean) as CalculationInfo[];

    return first[0];
  }

  if (!isRecord(v)) return undefined;

  const inputsRaw = pick(v, [
    'inputs',
    'input_values',
    'values',
    'variables',
    'operands',
  ]);

  const inputs: { label: string; value: string }[] = [];

  if (isRecord(inputsRaw)) {
    for (const [label, value] of Object.entries(inputsRaw)) {
      inputs.push({
        label,
        value:
          typeof value === 'object'
            ? JSON.stringify(value)
            : String(value),
      });
    }
  } else if (Array.isArray(inputsRaw)) {
    inputsRaw.forEach((it, i) => {
      if (isRecord(it)) {
        inputs.push({
          label:
            str(pick(it, ['name', 'label', 'metric', 'key'])) ??
            `Input ${i + 1}`,
          value:
            str(pick(it, ['value', 'amount'])) ?? JSON.stringify(it),
        });
      } else {
        inputs.push({
          label: `Input ${i + 1}`,
          value: String(it),
        });
      }
    });
  }

  const info: CalculationInfo = {
    summary: str(
      pick(v, [
        'summary',
        'description',
        'explanation',
        'reasoning',
        'steps',
      ]),
    ),
    formula: str(pick(v, ['formula', 'expression', 'equation'])),
    inputs,
    result: str(pick(v, ['result', 'value', 'answer', 'output'])),
  };

  return info.summary || info.formula || info.result || inputs.length
    ? info
    : undefined;
}

export function normalizeVerification(v: unknown): VerificationInfo {
  if (v === undefined || v === null) {
    return { status: 'not_available' };
  }

  if (typeof v === 'boolean') {
    return { status: v ? 'verified' : 'failed' };
  }

  const fromText = (
    s: string,
  ): VerificationInfo['status'] => {
    const t = s.toLowerCase();

    if (/^(verified|pass|passed|ok|valid|success|true|match|matched)/.test(t)) {
      return 'verified';
    }

    if (/^(fail|failed|invalid|mismatch|error|false|incorrect)/.test(t)) {
      return 'failed';
    }

    if (/^(pending|running|in_progress|queued)/.test(t)) {
      return 'pending';
    }

    return 'not_available';
  };

  if (typeof v === 'string') {
    const status = fromText(v);

    return {
      status,
      message: status === 'not_available' ? v : undefined,
    };
  }

  if (isRecord(v)) {
    const sv = pick(v, [
      'status',
      'result',
      'verified',
      'passed',
      'is_verified',
      'valid',
    ]);

    let status: VerificationInfo['status'] = 'not_available';

    if (typeof sv === 'boolean') {
      status = sv ? 'verified' : 'failed';
    } else if (typeof sv === 'string') {
      status = fromText(sv);
    }

    return {
      status,
      message: str(
        pick(v, [
          'message',
          'details',
          'reason',
          'notes',
          'explanation',
        ]),
      ),
    };
  }

  return { status: 'not_available' };
}

export function normalizeAsk(data: unknown): AskResult {
  const obj: Rec = isRecord(data) ? data : { answer: data };

  const answerRaw = pick(obj, [
    'answer',
    'response',
    'final_answer',
    'result',
    'output',
    'message',
  ]);

  const answer =
    typeof answerRaw === 'string'
      ? answerRaw
      : answerRaw !== undefined
        ? '```json\n' +
          JSON.stringify(answerRaw, null, 2) +
          '\n```'
        : '';

  return {
    answer,
    analysis: str(
      pick(obj, [
        'analysis',
        'financial_analysis',
        'explanation',
        'reasoning',
      ]),
    ),
    calculation: normalizeCalculation(
      pick(obj, [
        'calculation',
        'calculations',
        'calculation_result',
        'computation',
      ]),
    ),
    evidence: evidenceList(
      pick(obj, [
        'evidence',
        'supporting_evidence',
        'sources',
        'contexts',
        'context',
        'retrieved_chunks',
        'chunks',
        'facts',
      ]),
    ),
    citations: evidenceList(
      pick(obj, ['citations', 'source_citations', 'references']),
    ),
    verification: normalizeVerification(
      pick(obj, [
        'verification',
        'verification_status',
        'verified',
        'verifier',
      ]),
    ),
    raw: data,
  };
}

export function normalizeSearch(data: unknown): SearchHit[] {
  return toArray(data, [
    'results',
    'hits',
    'documents',
    'items',
    'data',
    'matches',
  ])
    .map((r, i): SearchHit | null => {
      if (typeof r === 'string') {
        return {
          id: String(i),
          title: `Result ${i + 1}`,
          text: r,
        };
      }

      if (!isRecord(r)) return null;

      const ev = normalizeEvidenceItem(r);

      return {
        id: str(pick(r, ['id', 'chunk_id', 'document_id'])) ?? String(i),
        title: ev?.documentName ?? ev?.metric ?? `Result ${i + 1}`,
        text: ev?.text ?? JSON.stringify(r),
        documentName: ev?.documentName,
        page: ev?.page,
        score: ev?.score,
      };
    })
    .filter((x): x is SearchHit => x !== null);
}
