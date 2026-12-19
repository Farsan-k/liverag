import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react';
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react';
import type { AppNotification } from '@/types';
import { uid } from '@/utils/format';
import { readJSON, writeJSON } from '@/utils/storage';

interface Ctx {
  notifications: AppNotification[];
  unread: number;
  notify: (n: { type: AppNotification['type']; title: string; message?: string }) => void;
  markAllRead: () => void;
  clear: () => void;
}

const NotificationContext = createContext<Ctx | null>(null);
const ICONS = { success: CheckCircle2, error: XCircle, info: Info, warning: AlertTriangle };
const TONES = { success: 'text-ok', error: 'text-bad', info: 'text-accent', warning: 'text-warn' };

export function NotificationProvider({ children }: { children: ReactNode }) {
  const [notifications, setNotifications] = useState<AppNotification[]>(() => readJSON<AppNotification[]>('notifications', []));
  const [toasts, setToasts] = useState<AppNotification[]>([]);

  const persist = (list: AppNotification[]) => writeJSON('notifications', list);

  const notify = useCallback<Ctx['notify']>((n) => {
    const item: AppNotification = { id: uid(), createdAt: new Date().toISOString(), read: false, ...n };
    setNotifications((prev) => {
      const next = [item, ...prev].slice(0, 30);
      persist(next);
      return next;
    });
    setToasts((prev) => [...prev, item]);
    window.setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== item.id)), n.type === 'error' ? 8000 : 4500);
  }, []);

  const markAllRead = useCallback(() => {
    setNotifications((prev) => {
      const next = prev.map((n) => ({ ...n, read: true }));
      persist(next);
      return next;
    });
  }, []);
  const clear = useCallback(() => {
    setNotifications([]);
    persist([]);
  }, []);

  const value = useMemo(() => ({ notifications, unread: notifications.filter((n) => !n.read).length, notify, markAllRead, clear }), [notifications, notify, markAllRead, clear]);

  return (
    <NotificationContext.Provider value={value}>
      {children}
      <div className="pointer-events-none fixed bottom-4 right-4 z-[80] flex w-[min(92vw,22rem)] flex-col gap-2" aria-live="polite">
        {toasts.map((t) => {
          const Icon = ICONS[t.type];
          return (
            <div key={t.id} className="pointer-events-auto flex animate-rise items-start gap-3 rounded-xl border border-line bg-surface p-3 shadow-pop">
              <Icon className={`mt-0.5 h-5 w-5 shrink-0 ${TONES[t.type]}`} />
              <div className="min-w-0 flex-1">
                <p className="text-sm font-medium">{t.title}</p>
                {t.message && <p className="mt-0.5 break-words text-sm text-muted">{t.message}</p>}
              </div>
              <button aria-label="Dismiss" className="rounded p-1 text-muted hover:bg-surface-2" onClick={() => setToasts((p) => p.filter((x) => x.id !== t.id))}>
                <X className="h-4 w-4" />
              </button>
            </div>
          );
        })}
      </div>
    </NotificationContext.Provider>
  );
}

export function useNotify(): Ctx {
  const ctx = useContext(NotificationContext);
  if (!ctx) throw new Error('useNotify must be used inside NotificationProvider');
  return ctx;
}
