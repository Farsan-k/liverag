import type { ReactNode } from 'react';
import { CheckCircle2, CircleDashed, Clock, HelpCircle, Loader2, XCircle } from 'lucide-react';
import { cn } from '@/utils/cn';
import type { DocStatus, VerificationStatus } from '@/types';

export type Tone = 'ok' | 'warn' | 'bad' | 'info' | 'neutral';
const TONES: Record<Tone, string> = {
  ok: 'bg-ok/10 text-ok',
  warn: 'bg-warn/10 text-warn',
  bad: 'bg-bad/10 text-bad',
  info: 'bg-accent-soft text-accent',
  neutral: 'bg-surface-2 text-muted',
};

export function Badge({ tone = 'neutral', children, className }: { tone?: Tone; children: ReactNode; className?: string }) {
  return <span className={cn('inline-flex items-center gap-1.5 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium', TONES[tone], className)}>{children}</span>;
}

const DOC: Record<DocStatus, { tone: Tone; label: string; icon: ReactNode }> = {
  completed: { tone: 'ok', label: 'Processed', icon: <CheckCircle2 className="h-3.5 w-3.5" /> },
  processing: { tone: 'info', label: 'Processing', icon: <Loader2 className="h-3.5 w-3.5 animate-spin" /> },
  uploaded: { tone: 'info', label: 'Uploaded', icon: <Clock className="h-3.5 w-3.5" /> },
  failed: { tone: 'bad', label: 'Failed', icon: <XCircle className="h-3.5 w-3.5" /> },
  unknown: { tone: 'neutral', label: 'Status unknown', icon: <HelpCircle className="h-3.5 w-3.5" /> },
};

export function DocStatusBadge({ status, raw }: { status: DocStatus; raw?: string }) {
  const s = DOC[status];
  return (
    <span title={raw ? `Backend status: ${raw}` : undefined}>
      <Badge tone={s.tone}>
        {s.icon}
        {status === 'unknown' && raw ? raw : s.label}
      </Badge>
    </span>
  );
}

const VER: Record<VerificationStatus, { tone: Tone; label: string; icon: ReactNode }> = {
  verified: { tone: 'ok', label: 'Verified', icon: <CheckCircle2 className="h-3.5 w-3.5" /> },
  failed: { tone: 'bad', label: 'Verification failed', icon: <XCircle className="h-3.5 w-3.5" /> },
  pending: { tone: 'warn', label: 'Verification pending', icon: <Clock className="h-3.5 w-3.5" /> },
  not_available: { tone: 'neutral', label: 'Not verified', icon: <CircleDashed className="h-3.5 w-3.5" /> },
};

export function VerificationBadge({ status }: { status: VerificationStatus }) {
  const v = VER[status];
  return (
    <Badge tone={v.tone}>
      {v.icon}
      {v.label}
    </Badge>
  );
}
