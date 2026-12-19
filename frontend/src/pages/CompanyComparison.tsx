import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { GitCompareArrows, Sparkles } from 'lucide-react';
import { useDocuments } from '@/context/DocumentsContext';
import { useSettings } from '@/context/SettingsContext';
import { useNotify } from '@/context/NotificationContext';
import { toApiError } from '@/services/api';
import { askQuestion } from '@/services/researchService';
import { getCompanyFinancials, listCompanyOptions, type CompanyFinancials } from '@/services/financialService';
import type { AskResult } from '@/types';
import { derive, fmtMetric, fmtPct, getVal, METRICS } from '@/utils/metrics';
import { useChartColors } from '@/hooks/useChartColors';
import { Button, LinkButton } from '@/components/common/Button';
import { Card, PageHeader } from '@/components/common/Card';
import { Banner, DemoBadge, EmptyState, Skeleton, Spinner } from '@/components/common/Feedback';
import { Select } from '@/components/common/Fields';
import { GroupedBars } from '@/components/financial/Charts';
import { Markdown } from '@/components/common/Markdown';
import { cn } from '@/utils/cn';

const ROWS: { label: string; get: (c: CompanyFinancials, year: number) => number | null; fmt: (v: number | null, cur: string) => string; higherIsBetter?: boolean }[] = [
  ...(['revenue', 'netIncome', 'totalAssets', 'totalLiabilities', 'operatingCashFlow'] as const).map((k) => ({
    label: METRICS.find((m) => m.key === k)!.label,
    get: (c: CompanyFinancials, y: number) => getVal(c.years.find((x) => x.year === y), k),
    fmt: (v: number | null, cur: string) => fmtMetric({ year: 0, label: '', values: { [k]: v } }, k, cur),
    higherIsBetter: k !== 'totalLiabilities',
  })),
  { label: 'Revenue growth', get: (c, y) => { const i = c.years.findIndex((x) => x.year === y); return derive(c.years[i], c.years[i - 1]).revenueGrowth; }, fmt: (v) => fmtPct(v), higherIsBetter: true },
  { label: 'Net profit margin', get: (c, y) => derive(c.years.find((x) => x.year === y)).netMargin, fmt: (v) => fmtPct(v), higherIsBetter: true },
];

export default function CompanyComparison() {
  const { documents } = useDocuments();
  const { demoData } = useSettings();
  const { notify } = useNotify();
  const colors = useChartColors();
  const options = useMemo(() => listCompanyOptions(documents, demoData), [documents, demoData]);
  const [selected, setSelected] = useState<string[]>([]);
  const [datasets, setDatasets] = useState<Record<string, CompanyFinancials | null>>({});
  const [year, setYear] = useState<number | null>(null);
  const [loading, setLoading] = useState(false);
  const [summary, setSummary] = useState<AskResult | null>(null);
  const [summarizing, setSummarizing] = useState(false);

  useEffect(() => {
    setSelected((s) => {
      const valid = s.filter((n) => options.some((o) => o.name === n));
      return valid.length || !options.length ? valid : options.slice(0, 2).map((o) => o.name);
    });
  }, [options]);

  useEffect(() => {
    let alive = true;
    setLoading(true);
    Promise.all(selected.map(async (n) => [n, await getCompanyFinancials(n, demoData)] as const)).then((pairs) => alive && setDatasets(Object.fromEntries(pairs))).finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [selected, demoData]);

  const loaded = selected.map((n) => datasets[n]).filter((d): d is CompanyFinancials => Boolean(d));
  const missing = selected.filter((n) => !datasets[n]);
  const years = useMemo(() => [...new Set(loaded.flatMap((c) => c.years.map((y) => y.year)))].sort(), [loaded]);
  useEffect(() => { if (years.length && (year === null || !years.includes(year))) setYear(years[years.length - 1]); }, [years, year]);

  const toggle = (name: string) => { setSummary(null); setSelected((s) => (s.includes(name) ? s.filter((n) => n !== name) : [...s, name])); };
  const allFromDocuments = selected.length >= 2 && selected.every((n) => options.find((o) => o.name === n)?.origin === 'documents');
  const anyDemo = loaded.some((c) => c.source === 'demo');

  const chartData = year === null ? [] : ROWS.slice(0, 2).map((r) => ({ label: r.label, ...Object.fromEntries(loaded.map((c) => [c.company, r.get(c, year)])) }));
  const palette = [colors.a, colors.b, colors.c, colors.d];

  const generate = async () => {
    setSummarizing(true);
    setSummary(null);
    try {
      setSummary(await askQuestion(`Compare ${selected.join(' and ')}${year ? ` for FY${year}` : ''}: revenue, revenue growth, net income, net profit margin, total assets, total liabilities and operating cash flow. Summarize the key differences.`));
    } catch (e) {
      notify({ type: 'error', title: 'Could not generate the summary', message: toApiError(e).message });
    } finally {
      setSummarizing(false);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader title="Company comparison" description="Pick two or more companies and a year to compare them side by side." actions={anyDemo ? <DemoBadge /> : undefined} />

      <Card title="Companies" subtitle={selected.length < 2 ? 'Select at least two' : `${selected.length} selected`} actions={<div className="w-36"><Select aria-label="Year" value={year ?? ''} onChange={(e) => setYear(Number(e.target.value))} disabled={!years.length}>{!years.length && <option value="">Year</option>}{years.map((y) => <option key={y} value={y}>FY{y}</option>)}</Select></div>}>
        {options.length === 0 ? (
          <EmptyState icon={<GitCompareArrows className="h-6 w-6" />} title="No companies available" description="Upload documents with a company name, or enable sample data in Settings." action={<LinkButton to="/documents" variant="primary">Upload a document</LinkButton>} />
        ) : (
          <div className="flex flex-wrap gap-2">
            {options.map((o) => {
              const on = selected.includes(o.name);
              return (
                <button key={o.name} onClick={() => toggle(o.name)} aria-pressed={on} className={cn('rounded-full border px-3.5 py-1.5 text-sm transition-colors', on ? 'border-accent bg-accent-soft font-medium text-accent' : 'border-line hover:bg-surface-2')}>
                  {o.name}{o.origin === 'demo' && <span className="ml-1.5 text-xs text-warn">sample</span>}
                </button>
              );
            })}
          </div>
        )}
      </Card>

      {selected.length < 2 && options.length > 0 ? (
        <Card><EmptyState icon={<GitCompareArrows className="h-6 w-6" />} title="Choose another company" description="A comparison needs at least two companies." /></Card>
      ) : loading ? (
        <Skeleton className="h-72" />
      ) : selected.length >= 2 && (
        <>
          {missing.length > 0 && <Banner tone="warn"><p className="font-medium">No structured figures for {missing.join(', ')}.</p><p className="mt-0.5 text-muted">The backend can't return financial metrics as data yet, so these companies are left out of the table and charts.</p></Banner>}
          {loaded.length >= 2 && year !== null && (
            <>
              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {loaded.map((c, i) => {
                  const idx = c.years.findIndex((y) => y.year === year);
                  const dd = derive(c.years[idx], c.years[idx - 1]);
                  return (
                    <div key={c.company} className="card p-4" style={{ borderTopColor: palette[i % 4], borderTopWidth: 3 }}>
                      <p className="truncate text-sm font-semibold">{c.company}</p>
                      <p className="tnum mt-2 text-2xl font-semibold">{fmtMetric(c.years[idx], 'revenue', c.currency)}</p>
                      <p className="text-xs text-muted">Revenue, FY{year}</p>
                      <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                        <div><dt className="text-xs text-muted">Growth</dt><dd className="tnum font-medium">{fmtPct(dd.revenueGrowth)}</dd></div>
                        <div><dt className="text-xs text-muted">Net margin</dt><dd className="tnum font-medium">{fmtPct(dd.netMargin)}</dd></div>
                      </dl>
                    </div>
                  );
                })}
              </div>

              <Card title={`Comparison table, FY${year}`} subtitle="Best value in each row is marked." bodyClassName="p-0">
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[560px]">
                    <thead className="border-b border-line"><tr><th className="th">Metric</th>{loaded.map((c) => <th key={c.company} className="th text-right">{c.company}</th>)}</tr></thead>
                    <tbody className="divide-y divide-line">
                      {ROWS.map((r) => {
                        const vals = loaded.map((c) => r.get(c, year));
                        const nums = vals.filter((v): v is number => v !== null);
                        const best = nums.length > 1 ? (r.higherIsBetter ? Math.max(...nums) : Math.min(...nums)) : null;
                        return (
                          <tr key={r.label}><td className="td">{r.label}</td>{loaded.map((c, i) => (
                            <td key={c.company} className={cn('td tnum text-right font-mono text-[13px]', vals[i] === null && 'text-muted', best !== null && vals[i] === best && 'font-semibold text-ok')}>{r.fmt(vals[i], c.currency)}{best !== null && vals[i] === best ? ' ✓' : ''}</td>
                          ))}</tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </Card>

              <Card title="Revenue and net income"><GroupedBars xKey="label" data={chartData} series={loaded.map((c, i) => ({ key: c.company, name: c.company, color: palette[i % 4] }))} /></Card>
            </>
          )}

          <Card title="AI comparison summary" subtitle="Generated by your backend from uploaded documents" actions={<Button variant="primary" size="sm" onClick={generate} loading={summarizing} disabled={!allFromDocuments}><Sparkles className="h-4 w-4" />Generate summary</Button>}>
            {!allFromDocuments ? <p className="text-sm text-muted">Available when every selected company comes from your uploaded documents. Sample companies have no filings behind them.</p>
              : summarizing ? <Spinner label="Comparing filings…" />
              : summary ? <><Markdown>{summary.answer}</Markdown><p className="mt-3 text-xs text-muted">Verification: {summary.verification.status.replace('_', ' ')}. <Link className="text-accent underline" to="/history">See saved research</Link></p></>
              : <p className="text-sm text-muted">Generate a written comparison of the selected companies for FY{year ?? '…'}.</p>}
          </Card>
        </>
      )}
    </div>
  );
}
