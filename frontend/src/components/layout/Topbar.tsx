import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Menu, Moon, Sun } from 'lucide-react';
import { useSettings } from '@/context/SettingsContext';
import { checkHealth } from '@/services/healthService';
import { IconButton } from '@/components/common/Button';
import { Breadcrumbs } from './Breadcrumbs';
import { GlobalSearch } from './GlobalSearch';
import { NotificationBell } from './NotificationBell';
import { cn } from '@/utils/cn';

export function Topbar({ onMenu }: { onMenu: () => void }) {
  const { resolvedTheme, toggleTheme, apiBaseUrl } = useSettings();
  const [online, setOnline] = useState<boolean | null>(null);

  useEffect(() => {
    let alive = true;
    const run = () => void checkHealth().then((h) => alive && setOnline(h.ok));
    run();
    const t = window.setInterval(run, 30_000);
    return () => {
      alive = false;
      window.clearInterval(t);
    };
  }, [apiBaseUrl]);

  return (
    <header className="sticky top-0 z-30 flex h-16 shrink-0 items-center gap-3 border-b border-line bg-surface/90 px-4 backdrop-blur lg:px-6">
      <IconButton label="Open menu" className="lg:hidden" onClick={onMenu}>
        <Menu className="h-5 w-5" />
      </IconButton>
      <Breadcrumbs />
      <div className="ml-auto flex w-full items-center justify-end gap-1.5 md:max-w-md lg:max-w-lg">
        <GlobalSearch />
        <IconButton label={resolvedTheme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'} onClick={toggleTheme}>
          {resolvedTheme === 'dark' ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
        </IconButton>
        <NotificationBell />
        <Link to="/settings" className="ml-1 flex items-center gap-2 rounded-lg py-1 pl-1 pr-2 hover:bg-surface-2" title="Open settings">
          <span className="relative flex h-8 w-8 items-center justify-center rounded-full bg-navy-800 text-xs font-semibold text-white">
            LR
            <span className={cn('absolute -bottom-0.5 -right-0.5 h-2.5 w-2.5 rounded-full border-2 border-surface', online === null ? 'bg-muted' : online ? 'bg-ok' : 'bg-bad')} />
          </span>
          <span className="hidden text-left leading-tight xl:block">
            <span className="block text-sm font-medium">Local workspace</span>
            <span className="block text-xs text-muted">{online === null ? 'Checking backend…' : online ? 'Backend connected' : 'Backend offline'}</span>
          </span>
        </Link>
      </div>
    </header>
  );
}
