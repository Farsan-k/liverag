import { useEffect, useRef, useState } from 'react';
import { AlertTriangle, Bell, CheckCircle2, Info, XCircle } from 'lucide-react';
import { useNotify } from '@/context/NotificationContext';
import { relativeTime } from '@/utils/format';
import { IconButton } from '@/components/common/Button';

const ICONS = { success: CheckCircle2, error: XCircle, info: Info, warning: AlertTriangle };
const TONES = { success: 'text-ok', error: 'text-bad', info: 'text-accent', warning: 'text-warn' };

export function NotificationBell() {
  const { notifications, unread, markAllRead, clear } = useNotify();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const on = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    document.addEventListener('mousedown', on);
    return () => document.removeEventListener('mousedown', on);
  }, []);

  return (
    <div ref={ref} className="relative">
      <IconButton
        label="Notifications"
        onClick={() => {
          setOpen((o) => !o);
          if (!open) window.setTimeout(markAllRead, 1200);
        }}
      >
        <Bell className="h-[18px] w-[18px]" />
        {unread > 0 && <span className="absolute right-1.5 top-1.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-accent px-1 text-[10px] font-semibold text-white dark:text-navy-950">{unread > 9 ? '9+' : unread}</span>}
      </IconButton>
      {open && (
        <div className="absolute right-0 top-11 z-40 w-[min(92vw,22rem)] rounded-xl border border-line bg-surface shadow-pop">
          <div className="flex items-center justify-between border-b border-line px-4 py-2.5">
            <p className="text-sm font-semibold">Notifications</p>
            {notifications.length > 0 && (
              <button className="text-xs text-accent hover:underline" onClick={clear}>
                Clear all
              </button>
            )}
          </div>
          <div className="max-h-80 overflow-y-auto">
            {notifications.length === 0 ? (
              <p className="px-4 py-8 text-center text-sm text-muted">Uploads, errors and status changes will show up here.</p>
            ) : (
              notifications.map((n) => {
                const Icon = ICONS[n.type];
                return (
                  <div key={n.id} className="flex gap-3 border-b border-line px-4 py-3 last:border-0">
                    <Icon className={`mt-0.5 h-4 w-4 shrink-0 ${TONES[n.type]}`} />
                    <div className="min-w-0">
                      <p className="text-sm font-medium">{n.title}</p>
                      {n.message && <p className="break-words text-sm text-muted">{n.message}</p>}
                      <p className="mt-0.5 text-xs text-muted">{relativeTime(n.createdAt)}</p>
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
