import type { ReactNode } from 'react';
import { KpiCard } from '@/components/common/Card';

export function MetricSection({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section>
      <div className="mb-3">
        <h2 className="text-base font-semibold">{title}</h2>
        {description && <p className="text-sm text-muted">{description}</p>}
      </div>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">{children}</div>
    </section>
  );
}

export function Kpi({ label, value, unavailable, delta, hint, note }: { label: string; value: string; unavailable: boolean; delta?: number | null; hint?: string; note?: string }) {
  return <KpiCard label={label} value={value} unavailable={unavailable} delta={delta} hint={hint} note={note} />;
}
