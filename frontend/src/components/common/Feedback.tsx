import type { ReactNode } from 'react';
import { AlertCircle, FlaskConical, Loader2, WifiOff } from 'lucide-react';
import { cn } from '@/utils/cn';
import type { ApiError } from '@/services/api';
import { Button } from './Button';

export function Spinner({ className, label }: { className?: string; label?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-2 text-sm text-muted', className)} role="status">
      <Loader2 className="h-4 w-4 animate-spin" />
      {label}
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn('skeleton', className)} aria-hidden />;
}

export function EmptyState({ icon, title, description, action }: { icon: ReactNode; title: string; description?: string; action?: ReactNode }) {
  return (
    <div className="flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-accent-soft text-accent">{icon}</div>
      <h3 className="text-base font-semibold">{title}</h3>
      {description && <p className="mt-1 max-w-md text-sm text-muted">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry, title }: { error: ApiError | Error | string; onRetry?: () => void; title?: string }) {
  const message = typeof error === 'string' ? error : error.message;
  const network = typeof error !== 'string' && 'kind' in error && error.kind === 'network';
  return (
    <div className="flex flex-col items-center px-6 py-10 text-center" role="alert">
      <div className="mb-3 flex h-11 w-11 items-center justify-center rounded-xl bg-bad/10 text-bad">{network ? <WifiOff className="h-5 w-5" /> : <AlertCircle className="h-5 w-5" />}</div>
      <h3 className="text-base font-semibold">{title ?? (network ? 'Backend unreachable' : 'Something went wrong')}</h3>
      <p className="mt-1 max-w-lg break-words text-sm text-muted">{message}</p>
      {onRetry && (
        <Button className="mt-4" size="sm" onClick={onRetry}>
          Try again
        </Button>
      )}
    </div>
  );
}

/** Marks any figure or chart that is not coming from the backend. */
export function DemoBadge({ className, text = 'Sample data' }: { className?: string; text?: string }) {
  return (
    <span className={cn('inline-flex items-center gap-1 rounded-md border border-warn/40 bg-warn/10 px-2 py-0.5 text-xs font-medium text-warn', className)} title="Illustrative values, not from your backend">
      <FlaskConical className="h-3 w-3" />
      {text}
    </span>
  );
}

export function Banner({ tone = 'info', children, action }: { tone?: 'info' | 'warn' | 'bad'; children: ReactNode; action?: ReactNode }) {
  const tones = { info: 'border-accent/30 bg-accent-soft', warn: 'border-warn/40 bg-warn/10', bad: 'border-bad/40 bg-bad/10' };
  return (
    <div className={cn('flex flex-wrap items-center justify-between gap-3 rounded-xl border px-4 py-3 text-sm', tones[tone])}>
      <div className="min-w-0 flex-1">{children}</div>
      {action}
    </div>
  );
}
