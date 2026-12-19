import { useState } from 'react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { useChartColors } from '@/hooks/useChartColors';
import { formatMoneyMillions } from '@/utils/format';

const axisMoney = (v: number) => (Math.abs(v) >= 1000 ? `${(v / 1000).toFixed(1)}B` : `${v}M`);

function useTooltipStyle() {
  const c = useChartColors();
  return {
    contentStyle: { background: c.tooltipBg, border: `1px solid ${c.tooltipBorder}`, borderRadius: 10, color: c.text, fontSize: 13 },
    labelStyle: { color: c.text, fontWeight: 600 },
    itemStyle: { color: c.text },
  };
}

export interface Series {
  key: string;
  name: string;
  color: string;
}

/** Line chart whose legend entries can be clicked to hide/show a series. */
export function TrendLines({ data, series, kind, currency = 'USD', height = 260 }: { data: Record<string, number | string | null>[]; series: Series[]; kind: 'money' | 'percent'; currency?: string; height?: number }) {
  const c = useChartColors();
  const tip = useTooltipStyle();
  const [hidden, setHidden] = useState<string[]>([]);
  const fmt = (v: unknown) => (typeof v === 'number' ? (kind === 'money' ? formatMoneyMillions(v, currency) : `${v.toFixed(1)}%`) : 'Not available');
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
        <CartesianGrid stroke={c.grid} vertical={false} />
        <XAxis dataKey="label" stroke={c.axis} tickLine={false} axisLine={false} fontSize={12} />
        <YAxis stroke={c.axis} tickLine={false} axisLine={false} fontSize={12} width={52} tickFormatter={kind === 'money' ? axisMoney : (v: number) => `${v}%`} />
        <Tooltip {...tip} formatter={(v) => fmt(v)} />
        {series.length > 1 && <Legend onClick={(e) => setHidden((h) => (h.includes(String(e.dataKey)) ? h.filter((k) => k !== String(e.dataKey)) : [...h, String(e.dataKey)]))} wrapperStyle={{ cursor: 'pointer', fontSize: 12 }} />}
        {series.map((s) => (
          <Line key={s.key} type="monotone" dataKey={s.key} name={s.name} stroke={s.color} strokeWidth={2.25} dot={{ r: 3 }} activeDot={{ r: 5 }} hide={hidden.includes(s.key)} connectNulls={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function GroupedBars({ data, series, currency = 'USD', height = 260, xKey = 'label' }: { data: Record<string, number | string | null>[]; series: Series[]; currency?: string; height?: number; xKey?: string }) {
  const c = useChartColors();
  const tip = useTooltipStyle();
  const [hidden, setHidden] = useState<string[]>([]);
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 8, right: 12, left: 0, bottom: 0 }} barCategoryGap="22%">
        <CartesianGrid stroke={c.grid} vertical={false} />
        <XAxis dataKey={xKey} stroke={c.axis} tickLine={false} axisLine={false} fontSize={12} interval={0} />
        <YAxis stroke={c.axis} tickLine={false} axisLine={false} fontSize={12} width={52} tickFormatter={axisMoney} />
        <Tooltip {...tip} cursor={{ fill: c.grid, opacity: 0.4 }} formatter={(v) => (typeof v === 'number' ? formatMoneyMillions(v, currency) : 'Not available')} />
        {series.length > 1 && <Legend onClick={(e) => setHidden((h) => (h.includes(String(e.dataKey)) ? h.filter((k) => k !== String(e.dataKey)) : [...h, String(e.dataKey)]))} wrapperStyle={{ cursor: 'pointer', fontSize: 12 }} />}
        {series.map((s) => (
          <Bar key={s.key} dataKey={s.key} name={s.name} fill={s.color} radius={[4, 4, 0, 0]} hide={hidden.includes(s.key)} />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}
