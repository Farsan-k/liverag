import type { MetricKey, YearFinancials } from '@/services/financialService';
import { formatMoneyMillions, formatPercent, formatRatio } from './format';

export type MetricGroup = 'revenue' | 'profitability' | 'balance' | 'cashflow';

export interface MetricDef {
  key: MetricKey;
  label: string;
  group: MetricGroup;
}

export const METRICS: MetricDef[] = [
  { key: 'revenue', label: 'Total revenue', group: 'revenue' },
  { key: 'grossProfit', label: 'Gross profit', group: 'profitability' },
  { key: 'operatingIncome', label: 'Operating income', group: 'profitability' },
  { key: 'netIncome', label: 'Net income', group: 'profitability' },
  { key: 'totalAssets', label: 'Total assets', group: 'balance' },
  { key: 'totalLiabilities', label: 'Total liabilities', group: 'balance' },
  { key: 'totalEquity', label: 'Total equity', group: 'balance' },
  { key: 'operatingCashFlow', label: 'Operating cash flow', group: 'cashflow' },
  { key: 'investingCashFlow', label: 'Investing cash flow', group: 'cashflow' },
  { key: 'financingCashFlow', label: 'Financing cash flow', group: 'cashflow' },
  { key: 'freeCashFlow', label: 'Free cash flow', group: 'cashflow' },
];

export const metricLabel = (k: MetricKey) => METRICS.find((m) => m.key === k)?.label ?? k;

const val = (y: YearFinancials | undefined, k: MetricKey): number | null => {
  const v = y?.values[k];
  return typeof v === 'number' && Number.isFinite(v) ? v : null;
};

export const ratio = (a: number | null, b: number | null): number | null => (a !== null && b !== null && b !== 0 ? a / b : null);
export const pct = (a: number | null, b: number | null): number | null => {
  const r = ratio(a, b);
  return r === null ? null : r * 100;
};

export interface Derived {
  revenueGrowth: number | null;
  grossMargin: number | null;
  operatingMargin: number | null;
  netMargin: number | null;
  debtToEquity: number | null;
}

/** Calculated in the browser from the reported figures – never taken from the backend. */
export function derive(year: YearFinancials | undefined, prior?: YearFinancials): Derived {
  const rev = val(year, 'revenue');
  const prevRev = val(prior, 'revenue');
  return {
    revenueGrowth: rev !== null && prevRev !== null && prevRev !== 0 ? ((rev - prevRev) / Math.abs(prevRev)) * 100 : null,
    grossMargin: pct(val(year, 'grossProfit'), rev),
    operatingMargin: pct(val(year, 'operatingIncome'), rev),
    netMargin: pct(val(year, 'netIncome'), rev),
    debtToEquity: ratio(val(year, 'totalLiabilities'), val(year, 'totalEquity')),
  };
}

export function fmtMetric(y: YearFinancials | undefined, k: MetricKey, currency: string): string {
  return formatMoneyMillions(val(y, k), currency);
}
export const fmtPct = (v: number | null) => formatPercent(v);
export const fmtRatio = (v: number | null) => formatRatio(v);
export const getVal = val;
