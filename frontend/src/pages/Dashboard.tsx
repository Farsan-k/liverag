import { useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { useDocuments } from '@/context/DocumentsContext';
import { useSettings } from '@/context/SettingsContext';
import { getCompanyFinancials, listCompanyOptions, type CompanyFinancials } from '@/services/financialService';
import { derive } from '@/utils/metrics';
import { useChartColors } from '@/hooks/useChartColors';
import { Card, PageHeader } from '@/components/common/Card';
import { DemoBadge, Skeleton } from '@/components/common/Feedback';
import { Select } from '@/components/common/Fields';
import { GroupedBars, TrendLines } from '@/components/financial/Charts';
import { OverviewCards } from '@/components/dashboard/OverviewCards';
import { QuickActions } from '@/components/dashboard/QuickActions';
import { RecentDocuments, RecentResearch } from '@/components/dashboard/RecentLists';

export default function Dashboard() {
  const { documents } = useDocuments();
  const { demoData } = useSettings();
  const colors = useChartColors();
  const options = useMemo(() => listCompanyOptions(documents, demoData), [documents, demoData]);
  const [company, setCompany] = useState('');
  const [data, setData] = useState<CompanyFinancials | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!company || !options.some((o) => o.name === company)) setCompany(options[0]?.name ?? '');
  }, [options, company]);

  useEffect(() => {
    if (!company) return setData(null);
    let alive = true;
    setLoading(true);
    getCompanyFinancials(company, demoData).then((d) => alive && setData(d)).finally(() => alive && setLoading(false));
    return () => { alive = false; };
  }, [company, demoData]);

  const rows = useMemo(
    () => (data?.years ?? []).map((y, i, arr) => {
      const d = derive(y, arr[i - 1]);
      return { label: y.label, revenue: y.values.revenue ?? null, netIncome: y.values.netIncome ?? null, netMargin: d.netMargin, operatingMargin: d.operatingMargin };
    }),
    [data],
  );

  return (
    <div className="space-y-6">
      <PageHeader title="Dashboard" description="Your document library, recent research and a financial snapshot in one place." />
      <OverviewCards />
      <QuickActions />

      <Card
        title="Financial analytics"
        subtitle={data ? `${data.company} · USD millions unless noted` : 'Structured financial metrics'}
        actions={
          <>
            {data?.source === 'demo' && <DemoBadge />}
            {options.length > 0 && (
              <div className="w-56"><Select aria-label="Company" value={company} onChange={(e) => setCompany(e.target.value)}>{options.map((o) => <option key={o.name}>{o.name}</option>)}</Select></div>
            )}
          </>
        }
      >
        {loading ? (
          <Skeleton className="h-64" />
        ) : !data ? (
          <p className="py-8 text-center text-sm text-muted">
            The backend doesn't expose structured financial metrics yet, so charts have nothing to show for uploaded companies. Ask in <Link className="text-accent underline" to="/chat">AI Research Chat</Link> for figures from your filings, or turn on sample data in <Link className="text-accent underline" to="/settings">Settings</Link> to preview these charts.
          </p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-2">
            <div><p className="mb-2 text-sm font-medium">Revenue trend</p><TrendLines data={rows} kind="money" currency={data.currency} series={[{ key: 'revenue', name: 'Revenue', color: colors.a }]} height={220} /></div>
            <div><p className="mb-2 text-sm font-medium">Net income trend</p><TrendLines data={rows} kind="money" currency={data.currency} series={[{ key: 'netIncome', name: 'Net income', color: colors.b }]} height={220} /></div>
            <div><p className="mb-2 text-sm font-medium">Profit margin</p><TrendLines data={rows} kind="percent" series={[{ key: 'operatingMargin', name: 'Operating margin', color: colors.c }, { key: 'netMargin', name: 'Net margin', color: colors.b }]} height={220} /></div>
            <div><p className="mb-2 text-sm font-medium">Financial performance overview</p><GroupedBars data={rows} currency={data.currency} series={[{ key: 'revenue', name: 'Revenue', color: colors.a }, { key: 'netIncome', name: 'Net income', color: colors.b }]} height={220} /></div>
          </div>
        )}
      </Card>

      <div className="grid gap-6 xl:grid-cols-[1.35fr_1fr]">
        <RecentDocuments />
        <RecentResearch />
      </div>
    </div>
  );
}
