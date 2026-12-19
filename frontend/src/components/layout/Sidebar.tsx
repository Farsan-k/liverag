import { NavLink } from 'react-router-dom';
import { ChevronsLeft, ChevronsRight, X } from 'lucide-react';
import { useSettings } from '@/context/SettingsContext';
import { cn } from '@/utils/cn';
import { LogoMark } from './Logo';
import { NAV } from './nav';

interface Props {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

function Nav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  return (
    <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          title={collapsed ? label : undefined}
          onClick={onNavigate}
          className={({ isActive }) =>
            cn(
              'group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
              collapsed && 'justify-center px-0',
              isActive ? 'bg-navy-800 text-white' : 'text-navy-300 hover:bg-navy-900 hover:text-white',
            )
          }
        >
          {({ isActive }) => (
            <>
              {isActive && <span className="absolute left-0 top-2 bottom-2 w-0.5 rounded-full bg-[#4c8dff]" />}
              <Icon className="h-[18px] w-[18px] shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  );
}

export function Sidebar({ mobileOpen, onCloseMobile }: Props) {
  const { sidebarCollapsed, update } = useSettings();
  return (
    <>
      {/* Desktop */}
      <aside className={cn('hidden shrink-0 flex-col border-r border-navy-800 bg-navy-950 transition-[width] duration-200 lg:flex', sidebarCollapsed ? 'w-[72px]' : 'w-64')}>
        <div className={cn('flex h-16 items-center gap-3 border-b border-navy-800 px-4', sidebarCollapsed && 'justify-center px-0')}>
          <LogoMark />
          {!sidebarCollapsed && (
            <div className="leading-tight">
              <p className="text-base font-semibold text-white">LiveRAG</p>
              <p className="text-xs text-navy-300">Financial research</p>
            </div>
          )}
        </div>
        <Nav collapsed={sidebarCollapsed} />
        <div className="border-t border-navy-800 p-3">
          <button onClick={() => update({ sidebarCollapsed: !sidebarCollapsed })} className={cn('flex w-full items-center gap-3 rounded-lg px-3 py-2 text-sm text-navy-300 hover:bg-navy-900 hover:text-white', sidebarCollapsed && 'justify-center px-0')} aria-label={sidebarCollapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
            {sidebarCollapsed ? <ChevronsRight className="h-[18px] w-[18px]" /> : <ChevronsLeft className="h-[18px] w-[18px]" />}
            {!sidebarCollapsed && 'Collapse'}
          </button>
        </div>
      </aside>

      {/* Mobile drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-navy-950/60" onClick={onCloseMobile} />
          <aside className="absolute inset-y-0 left-0 flex w-72 max-w-[85vw] animate-rise flex-col bg-navy-950">
            <div className="flex h-16 items-center justify-between border-b border-navy-800 px-4">
              <div className="flex items-center gap-3">
                <LogoMark />
                <p className="text-base font-semibold text-white">LiveRAG</p>
              </div>
              <button aria-label="Close menu" onClick={onCloseMobile} className="rounded-lg p-2 text-navy-300 hover:bg-navy-900 hover:text-white">
                <X className="h-5 w-5" />
              </button>
            </div>
            <Nav collapsed={false} onNavigate={onCloseMobile} />
          </aside>
        </div>
      )}
    </>
  );
}
