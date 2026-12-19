import { AlertCircle, Check, CircleDashed, Loader2 } from 'lucide-react';
import type { StageReport } from '@/types';
import { cn } from '@/utils/cn';

const COPY = { done: 'Confirmed by backend', active: 'In progress', failed: 'Failed', unconfirmed: 'Not confirmed by backend' } as const;

export function ProcessingStages({ stages }: { stages: StageReport[] }) {
  return (
    <ol className="space-y-0">
      {stages.map((s, i) => (
        <li key={s.key} className="relative flex gap-3 pb-5 last:pb-0">
          {i < stages.length - 1 && <span className={cn('absolute left-[13px] top-7 h-[calc(100%-1.5rem)] w-px', s.state === 'done' ? 'bg-ok/50' : 'bg-line')} />}
          <span className={cn('z-10 flex h-7 w-7 shrink-0 items-center justify-center rounded-full border', s.state === 'done' && 'border-ok bg-ok/10 text-ok', s.state === 'active' && 'border-accent bg-accent-soft text-accent', s.state === 'failed' && 'border-bad bg-bad/10 text-bad', s.state === 'unconfirmed' && 'border-line bg-surface text-muted')}>
            {s.state === 'done' ? <Check className="h-4 w-4" /> : s.state === 'active' ? <Loader2 className="h-4 w-4 animate-spin" /> : s.state === 'failed' ? <AlertCircle className="h-4 w-4" /> : <CircleDashed className="h-4 w-4" />}
          </span>
          <div className="pt-0.5">
            <p className={cn('text-sm font-medium', s.state === 'unconfirmed' && 'text-muted')}>{s.label}</p>
            <p className="text-xs text-muted">{COPY[s.state]}</p>
          </div>
        </li>
      ))}
    </ol>
  );
}
