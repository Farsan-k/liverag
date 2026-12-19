import type { DocumentRecord } from '@/types';
import { DEMO_COMPANIES } from './demoData';

export type MetricKey =
  | 'revenue' | 'grossProfit' | 'operatingIncome' | 'netIncome'
  | 'totalAssets' | 'totalLiabilities' | 'totalEquity'
  | 'operatingCashFlow' | 'investingCashFlow' | 'financingCashFlow' | 'freeCashFlow';

export interface YearFinancials {
  year: number;
  label: string;
  values: Partial<Record<MetricKey, number | null>>;
}

export interface CompanyFinancials {
  company: string;
  currency: string;
  /** Money values are in millions of `currency`. */
  source: 'demo' | 'backend';
  years: YearFinancials[];
}

export interface CompanyOption {
  name: string;
  origin: 'documents' | 'demo';
  documentCount: number;
}

/**
 * The existing backend has no endpoint that returns structured financial metrics
 * (revenue by year, balance sheet, cash flow, …). When one exists, set its path
 * here and map the response to CompanyFinancials in `fetchBackendFinancials`.
 * Until then, uploaded companies report "not available" and sample companies
 * (clearly labelled) fill the screens.
 */
export const BACKEND_FINANCIALS_ENDPOINT: string | null = null;

async function fetchBackendFinancials(_company: string): Promise<CompanyFinancials | null> {
  if (!BACKEND_FINANCIALS_ENDPOINT) return null;
  return null; // TODO: call the endpoint and map the response here.
}

export function listCompanyOptions(documents: DocumentRecord[], includeDemo: boolean): CompanyOption[] {
  const counts = new Map<string, number>();
  for (const d of documents) if (d.company) counts.set(d.company, (counts.get(d.company) ?? 0) + 1);
  const real: CompanyOption[] = [...counts.entries()].map(([name, documentCount]) => ({ name, origin: 'documents', documentCount }));
  const demo: CompanyOption[] = includeDemo ? DEMO_COMPANIES.map((c) => ({ name: c.company, origin: 'demo', documentCount: 0 })) : [];
  return [...real.sort((a, b) => a.name.localeCompare(b.name)), ...demo];
}

export async function getCompanyFinancials(company: string, includeDemo: boolean): Promise<CompanyFinancials | null> {
  const fromBackend = await fetchBackendFinancials(company);
  if (fromBackend) return fromBackend;
  if (includeDemo) return DEMO_COMPANIES.find((c) => c.company === company) ?? null;
  return null;
}
