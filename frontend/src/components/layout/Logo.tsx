export function LogoMark({ className = 'h-8 w-8' }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden>
      <rect width="32" height="32" rx="8" fill="#12263f" />
      <rect x="7" y="16" width="4" height="9" rx="1" fill="#9db4d3" />
      <rect x="14" y="11" width="4" height="14" rx="1" fill="#9db4d3" />
      <rect x="21" y="7" width="4" height="18" rx="1" fill="#4c8dff" />
      <circle cx="25" cy="6" r="2.5" fill="#34d399" />
    </svg>
  );
}
