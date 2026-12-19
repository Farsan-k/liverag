import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { BarChart3 } from 'lucide-react';
import { useDocuments } from '@/context/DocumentsContext';
import { useSettings } from '@/context/SettingsContext';
import { getCompanyFinancials, listCompanyOptions, type CompanyFinancials, type MetricKey } from '@/services/financialService';
import { derive, fmtMetric, fmtPct, fmtRatio, getVal, METRICS } from '@/utils/metrics';
import { useChartColors } from '@/hooks/useChartColors';
import { Card, PageHeader } from '@/components/common/Card';
import { Banner, DemoBadge, EmptyState, Skeleton } from '@/components/common/Feedback';
import { Select } from '@/components/common/Fields';
import { LinkButton } from '@/components/common/Button';
import { GroupedBars, TrendLines } from '@/components/financial/Charts';
import { Kpi, MetricSection } from '@/components/financial/MetricSection';
import { cn } from '@/utils/cn';

export default function FinancialAnalysis() {
  const { documents } = useDocuments();
  const { demoData } = useSettings();
  const colors = useChartColors();
  const options = useMemo(() => listCompanyOptions(documents, demoData), [documents, demoData]);
  const [company, setCompany] = useState('');
  const [year, setYear] = useState<number | null>(null);
  const [data, setData] = useState<CompanyFinancials | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!options.some((o) => o.name === company)) setCompany(options[0]?.name ?? '');
  }, [options, company]);

  useEffect(() => {
    if (!company) return setData(null);
    let alive = true;
    setLoading(true);
    getCompanyFinancials(company, demoData).then((d) => { if (alive) { setData(d); setYear(d ? d.years[d.years.length - 1]?.year ?? null : null); } }).finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [company, demoData]);

  const idx = data?.years.findIndex((y) => y.year === year) ?? -1;
  const current = idx >= 0 ? data?.years[idx] : undefined;
  const prior = idx > 0 ? data?.years[idx - 1] : undefined;
  const d = derive(current, prior);
  const cur = data?.currency ?? 'USD';

  const money = (k: MetricKey) => {
    const v = getVal(current, k);
    const p = getVal(prior, k);
    const delta = v !== null && p !== null && p !== 0 ? ((v - p) / Math.abs(p)) * 100 : null;
    return <Kpi key={k} label={METRICS.find((m) => m.key === k)!.label} value={fmtMetric(current, k, cur)} unavailable={v === null} delta={delta} hint={delta !== null ? `vs ${prior?.label}` : undefined} />;
  };
  const derived = (label: string, v: number | null, text: string, note: string) => <Kpi label={label} value={text} unavailable={v === null} note={v === null ? undefined : note} />;

  const rows = (data?.years ?? []).map((y, i, a) => {
    const dd = derive(y, a[i - 1]);
    return { label: y.label, revenue: getVal(y, 'revenue'), netIncome: getVal(y, 'netIncome'), grossMargin: dd.grossMargin, operatingMargin: dd.operatingMargin, netMargin: dd.netMargin, growth: dd.revenueGrowth, ocf: getVal(y, 'operatingCashFlow'), icf: getVal(y, 'investingCashFlow'), fcf: getVal(y, 'financingCashFlow'), free: getVal(y, 'freeCashFlow') };
  });

  return (
    <div className="space-y-6">
      <PageHeader title="Financial analysis" description="Revenue, profitability, balance sheet and cash flow for one company and year." actions={data?.source === 'demo' ? <DemoBadge /> : undefined} />

      <Card bodyClassName="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <label className="block"><span className="mb-1 block text-sm font-medium">Company</span>
          <Select value={company} onChange={(e) => setCompany(e.target.value)} disabled={!options.length}>
            {!options.length && <option>No companies yet</option>}
            {options.map((o) => <option key={o.name} value={o.name}>{o.name}{o.origin === 'documents' ? ` (${o.documentCount} doc${o.documentCount > 1 ? 's' : ''})` : ''}</option>)}
          </Select>
        </label>
        <label className="block"><span className="mb-1 block text-sm font-medium">Financial year</span>
          <Select value={year ?? ''} onChange={(e) => setYear(Number(e.target.value))} disabled={!data}>
            {!data && <option value="">No data</option>}
            {data?.years.map((y) => <option key={y.year} value={y.year}>{y.label}</option>)}
          </Select>
        </label>
      </Card>

      {!options.length ? (
        <Card><EmptyState icon={<BarChart3 className="h-6 w-6" />} title="No companies to analyze" description="Upload a filing with a company name, or turn on sample data in Settings to preview this page." action={<LinkButton to="/documents" variant="primary">Upload a document</LinkButton>} /></Card>
      ) : loading ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{Array.from({ length: 8 }).map((_, i) => <Skeleton key={i} className="h-28" />)}</div>
      ) : !data ? (
        <>
          <Banner tone="warn">
            <p className="font-medium">Structured metrics aren't available for {company}.</p>
            <p className="mt-0.5 text-muted">Your backend currently answers financial questions through <code className="font-mono text-xs">/ask</code> but has no endpoint that returns revenue, balance sheet or cash flow figures as data. Nothing is estimated here.</p>
          </Banner>
          <Card title="What you can do now">
            <div className="flex flex-wrap gap-2">
              <LinkButton to={`/chat?q=${encodeURIComponent(`What was ${company}'s total revenue, net income and operating cash flow in the latest fiscal year?`)}`} variant="primary">Ask AI for these figures</LinkButton>
              <LinkButton to="/settings">Review settings</LinkButton>
            </div>
            <p className="mt-3 text-sm text-muted">Metrics below would show “Not available”: {METRICS.map((m) => m.label.toLowerCase()).join(', ')}.</p>
          </Card>
        </>
      ) : (
        <>
          <MetricSection title="Revenue" description={`${current?.label ?? ''}${prior ? ` compared with ${prior.label}` : ''}`}>
            {money('revenue')}
            {derived('Revenue growth', d.revenueGrowth, fmtPct(d.revenueGrowth), `Year over year, vs ${prior?.label}`)}
            {derived('Year-over-year change', d.revenueGrowth === null || !prior ? null : (getVal(current, 'revenue')! - getVal(prior, 'revenue')!), d.revenueGrowth === null || !prior ? 'Not available' : fmtMetric({ year: 0, label: '', values: { revenue: getVal(current, 'revenue')! - getVal(prior, 'revenue')! } }, 'revenue', cur), 'Absolute change in revenue')}
          </MetricSection>

          <MetricSection title="Profitability" description="Margins are calculated here from the reported figures.">
            {money('grossProfit')}
            {derived('Gross profit margin', d.grossMargin, fmtPct(d.grossMargin), 'Gross profit ÷ revenue')}
            {money('operatingIncome')}
            {derived('Operating margin', d.operatingMargin, fmtPct(d.operatingMargin), 'Operating income ÷ revenue')}
            {money('netIncome')}
            {derived('Net profit margin', d.netMargin, fmtPct(d.netMargin), 'Net income ÷ revenue')}
          </MetricSection>

          <MetricSection title="Balance sheet">
            {money('totalAssets')}{money('totalLiabilities')}{money('totalEquity')}
            {derived('Debt-to-equity', d.debtToEquity, fmtRatio(d.debtToEquity), 'Total liabilities ÷ total equity')}
          </MetricSection>

          <MetricSection title="Cash flow">
            {money('operatingCashFlow')}{money('investingCashFlow')}{money('financingCashFlow')}{money('freeCashFlow')}
          </MetricSection>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card title="Revenue vs net income"><GroupedBars data={rows} currency={cur} series={[{ key: 'revenue', name: 'Revenue', color: colors.a }, { key: 'netIncome', name: 'Net income', color: colors.b }]} /></Card>
            <Card title="Profit margin trends" subtitle="Click a legend entry to hide a line"><TrendLines data={rows} kind="percent" series={[{ key: 'grossMargin', name: 'Gross margin', color: colors.a }, { key: 'operatingMargin', name: 'Operating margin', color: colors.c }, { key: 'netMargin', name: 'Net margin', color: colors.b }]} /></Card>
            <Card title="Cash flow by year"><GroupedBars data={rows} currency={cur} series={[{ key: 'ocf', name: 'Operating', color: colors.b }, { key: 'icf', name: 'Investing', color: colors.c }, { key: 'fcf', name: 'Financing', color: colors.d }]} /></Card>
            <Card title="Revenue growth"><TrendLines data={rows} kind="percent" series={[{ key: 'growth', name: 'YoY revenue growth', color: colors.a }]} /></Card>
          </div>

          <Card title="Financial year comparison" subtitle={`All years for ${data.company}. The selected year is highlighted.`} bodyClassName="p-0">
            <div className="overflow-x-auto">
              <table className="w-full min-w-[560px]">
                <thead className="border-b border-line"><tr><th className="th">Metric</th>{data.years.map((y) => <th key={y.year} className={cn('th text-right', y.year === year && 'text-accent')}>{y.label}</th>)}</tr></thead>
                <tbody className="divide-y divide-line">
                  {METRICS.map((m) => (
                    <tr key={m.key}><td className="td">{m.label}</td>{data.years.map((y) => <td key={y.year} className={cn('td tnum text-right font-mono text-[13px]', y.year === year && 'bg-accent-soft/60 font-medium', getVal(y, m.key) === null && 'text-muted')}>{fmtMetric(y, m.key, cur)}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          {data.source === 'demo' && <p className="text-xs text-muted">Sample figures are invented for layout preview. Uploaded companies show “Not available” until the backend provides structured metrics. <Link to="/settings" className="text-accent underline">Settings</Link></p>}
        </>
      )}
    </div>
  );
}
