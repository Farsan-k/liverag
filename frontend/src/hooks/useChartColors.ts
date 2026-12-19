import { useSettings } from '@/context/SettingsContext';

export interface ChartColors {
  a: string; b: string; c: string; d: string; grid: string; axis: string; tooltipBg: string; tooltipBorder: string; text: string;
}

export function useChartColors(): ChartColors {
  const { resolvedTheme } = useSettings();
  return resolvedTheme === 'dark'
    ? { a: '#6096ff', b: '#34d399', c: '#f0b13c', d: '#c084fc', grid: '#213452', axis: '#8c9eb8', tooltipBg: '#0d1a2e', tooltipBorder: '#213452', text: '#e7edf7' }
    : { a: '#2563eb', b: '#108a60', c: '#b7790c', d: '#7c3aed', grid: '#e0e6ef', axis: '#62728a', tooltipBg: '#ffffff', tooltipBorder: '#e0e6ef', text: '#0d1a2e' };
}
