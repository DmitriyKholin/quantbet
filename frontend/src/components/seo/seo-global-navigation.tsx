import Link from 'next/link';

const primaryLinks = [
  { href: '/', label: 'Главная' },
  { href: '/predictions', label: 'Прогнозы' },
  { href: '/champions-league/predictions', label: 'Лига Чемпионов' },
  { href: '/features/value-bets', label: 'Value Bets' },
  { href: '/tools', label: 'Инструменты' },
];

const toolLinks = [
  { href: '/tools/kelly-calculator', label: 'Kelly Calculator' },
  { href: '/tools/value-bet-calculator', label: 'Value Bet Calculator' },
  { href: '/tools/implied-probability-calculator', label: 'Implied Probability' },
];

export function SeoGlobalNavigation() {
  return (
    <nav
      aria-label="Основная SEO-навигация QuantBet"
      className="border-b border-white/[0.06] bg-[#050814]/95 backdrop-blur-xl"
    >
      <div className="mx-auto max-w-7xl overflow-hidden px-4 py-3 md:px-6">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div className="mobile-seo-nav-row flex items-center gap-2 overflow-x-auto lg:flex-wrap">
            {primaryLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="shrink-0 whitespace-nowrap rounded-full border border-white/[0.08] bg-white/[0.03] px-3 py-2 text-xs font-bold text-slate-300 transition hover:border-blue-500/40 hover:bg-blue-500/10 hover:text-blue-300"
              >
                {link.label}
              </Link>
            ))}
          </div>

          <div className="mobile-seo-nav-row flex items-center gap-2 overflow-x-auto lg:flex-wrap">
            {toolLinks.map((link) => (
              <Link
                key={link.href}
                href={link.href}
                className="shrink-0 whitespace-nowrap rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-2 text-xs font-bold text-emerald-300 transition hover:border-emerald-400/40 hover:bg-emerald-500/15"
              >
                {link.label}
              </Link>
            ))}
          </div>
        </div>
      </div>
    </nav>
  );
}
