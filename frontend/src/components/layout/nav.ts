import { BarChart3, FileText, GitCompareArrows, History, LayoutDashboard, MessageSquareText, Settings, ShieldCheck, type LucideIcon } from 'lucide-react';

export interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
}

export const NAV: NavItem[] = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/chat', label: 'AI Research Chat', icon: MessageSquareText },
  { to: '/analysis', label: 'Financial Analysis', icon: BarChart3 },
  { to: '/comparison', label: 'Company Comparison', icon: GitCompareArrows },
  { to: '/history', label: 'Research History', icon: History },
  { to: '/evidence', label: 'Evidence & Verification', icon: ShieldCheck },
  { to: '/settings', label: 'Settings', icon: Settings },
];
