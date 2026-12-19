import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { ENV } from '@/config/env';
import { readJSON, writeJSON } from '@/utils/storage';

export type ThemePref = 'light' | 'dark' | 'system';
export type Density = 'comfortable' | 'compact';

export interface Settings {
  theme: ThemePref;
  sidebarCollapsed: boolean;
  density: Density;
  demoData: boolean;
  apiBaseUrl: string;
}

interface Ctx extends Settings {
  resolvedTheme: 'light' | 'dark';
  update: (patch: Partial<Settings>) => void;
  toggleTheme: () => void;
}

const DEFAULTS: Settings = { theme: 'system', sidebarCollapsed: false, density: 'comfortable', demoData: ENV.demoDataDefault, apiBaseUrl: '' };
const SettingsContext = createContext<Ctx | null>(null);

const systemDark = () => typeof window !== 'undefined' && window.matchMedia('(prefers-color-scheme: dark)').matches;

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [settings, setSettings] = useState<Settings>(() => ({ ...DEFAULTS, ...readJSON<Partial<Settings>>('settings', {}) }));
  const [sysDark, setSysDark] = useState(systemDark);

  useEffect(() => {
    const mq = window.matchMedia('(prefers-color-scheme: dark)');
    const on = () => setSysDark(mq.matches);
    mq.addEventListener('change', on);
    return () => mq.removeEventListener('change', on);
  }, []);

  const resolvedTheme: 'light' | 'dark' = settings.theme === 'system' ? (sysDark ? 'dark' : 'light') : settings.theme;

  useEffect(() => {
    document.documentElement.classList.toggle('dark', resolvedTheme === 'dark');
  }, [resolvedTheme]);

  useEffect(() => writeJSON('settings', settings), [settings]);

  const update = useCallback((patch: Partial<Settings>) => setSettings((s) => ({ ...s, ...patch })), []);
  const toggleTheme = useCallback(() => setSettings((s) => ({ ...s, theme: (s.theme === 'system' ? (systemDark() ? 'dark' : 'light') : s.theme) === 'dark' ? 'light' : 'dark' })), []);

  const value = useMemo(() => ({ ...settings, resolvedTheme, update, toggleTheme }), [settings, resolvedTheme, update, toggleTheme]);
  return <SettingsContext.Provider value={value}>{children}</SettingsContext.Provider>;
}

export function useSettings(): Ctx {
  const ctx = useContext(SettingsContext);
  if (!ctx) throw new Error('useSettings must be used inside SettingsProvider');
  return ctx;
}
