// Line icons drawn for ShambaPay (24 x 24, stroke follows the text colour).
const PATHS = {
  home: <path d="M3 11 12 4l9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />,
  record: <><circle cx="12" cy="12" r="9" /><path d="M12 8v8M8 12h8" /></>,
  deliveries: <><rect x="5" y="4" width="14" height="17" rx="2" /><path d="M9 4h6v3H9zM9 11h6M9 15h4" /></>,
  farmers: <><circle cx="9" cy="8" r="3.5" /><path d="M2.5 20a6.5 6.5 0 0 1 13 0M16 4.5a3.5 3.5 0 0 1 0 7M18 14a6 6 0 0 1 3.5 6" /></>,
  prices: <><path d="M20.5 13.5 13.5 20.5a1.5 1.5 0 0 1-2.1 0L3 12V3h9l8.5 8.4a1.5 1.5 0 0 1 0 2.1z" /><circle cx="7.5" cy="7.5" r="1.5" /></>,
  deductions: <><circle cx="12" cy="12" r="9" /><path d="M8 12h8" /></>,
  payruns: <><rect x="3" y="6" width="18" height="14" rx="2" /><path d="M3 10h18M16 15h2M6 6l10-3 1 3" /></>,
  lots: <path d="M21 8 12 3 3 8v8l9 5 9-5zM3 8l9 5 9-5M12 13v8" />,
  buyers: <path d="M3 9 4.5 4h15L21 9M3 9h18v11H3zM9 20v-6h6v6" />,
  reports: <path d="M3 20h18M6 16v-5M11 16V6M16 16v-8M21 16v-3" />,
  sms: <path d="M4 5h16v11H8l-4 4zM8 9h8M8 12h5" />,
  audit: <path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6zM9 12l2 2 4-4" />,
  settings: <><path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1" /><circle cx="15" cy="6" r="2" /><circle cx="9" cy="12" r="2" /><circle cx="17" cy="18" r="2" /></>,
  leaf: <path d="M5 19c0-9 6-14 15-14 0 9-5 15-14 15zM5 19c3-4 6-7 10-9" />,
  logout: <path d="M15 4h4v16h-4M10 8l-4 4 4 4M6 12h10" />,
  scale: <path d="M12 4v16M6 20h12M5 7h14M8 7l-3 7h6zM16 7l-3 7h6z" />,
  clock: <><circle cx="12" cy="12" r="9" /><path d="M12 7v5l3 2" /></>,
  cash: <><rect x="2" y="6" width="20" height="12" rx="2" /><circle cx="12" cy="12" r="2.5" /><path d="M6 10v4M18 10v4" /></>,
  send: <path d="M4 12 20 4l-6 16-3-7zM11 13l9-9" />,
  alert: <path d="M12 3 22 20H2zM12 10v4M12 17v.5" />,
  check: <><circle cx="12" cy="12" r="9" /><path d="m8 12 3 3 5-6" /></>,
  sprout: <path d="M12 21v-9M12 12c0-4-3-6-7-6 0 4 3 6 7 6zM12 14c0-4 3-6 7-6 0 4-3 6-7 6z" />,
  menu: <path d="M4 6h16M4 12h16M4 18h16" />,
  arrow: <path d="M5 12h14M13 6l6 6-6 6" />,
  phone: <><rect x="7" y="3" width="10" height="18" rx="2" /><path d="M11 18h2" /></>,
} as const;

export type IconName = keyof typeof PATHS;

export function Icon({ name, className = "h-5 w-5" }: { name: IconName; className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden="true">
      {PATHS[name]}
    </svg>
  );
}
