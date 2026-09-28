import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Betting Guides — аналитика ставок, value betting и probability',
  description:
    'Материалы QuantBet по betting analytics: implied probability, fair odds, value betting, CLV и практические инструменты для анализа ставок.',
  alternates: {
    canonical: '/betting',
  },
  openGraph: {
    title: 'Betting Guides — аналитика ставок, value betting и probability',
    description:
      'Подборка материалов QuantBet: implied probability, fair odds, CLV, value betting и betting analytics.',
    url: '/betting',
  },
};

const articles = [
  {
    href: '/betting/implied-probability-calculator',
    title: 'Implied Probability',
    description: 'Как переводить коэффициент букмекера в вероятность и использовать это в анализе ставок.',
  },
  {
    href: '/betting/value-betting',
    title: 'Value Betting',
    description: 'Как находить ставки с перевесом и считать положительное математическое ожидание.',
  },
  {
    href: '/betting/fair-odds',
    title: 'Fair Odds',
    description: 'Как считать справедливый коэффициент на основе собственной оценки вероятности.',
  },
  {
    href: '/betting/closing-line-value',
    title: 'Closing Line Value (CLV)',
    description: 'Почему важно сравнивать свою ставку с линией закрытия и как оценивать качество решений.',
  },
];

const tools = [
  {
    href: '/tools/implied-probability-calculator',
    title: 'Implied Probability Calculator',
    description: 'Быстрый перевод коэффициента в вероятность.',
  },
  {
    href: '/tools/value-bet-calculator',
    title: 'Value Bet Calculator',
    description: 'Проверка expected value и наличия перевеса в ставке.',
  },
];

export default function BettingHubPage() {
  const url = 'https://quantbet.ru/betting';

  return (
    <SeoPageLayout
      badge="BETTING GUIDES / ANALYTICS / TOOLS"
      title="Betting guides и инструменты QuantBet"
      description="Статьи и калькуляторы по implied probability, value betting, fair odds и CLV для более системного анализа ставок."
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Betting', url },
        ]}
      />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Гайды по betting analytics</h2>
        <div className="grid gap-4 md:gap-6">
          {articles.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="block rounded-2xl border border-white/[0.06] bg-white/[0.02] p-5 hover:bg-white/[0.04] transition-colors"
            >
              <div className="text-lg md:text-xl font-bold text-white mb-2">{item.title}</div>
              <p className="text-slate-300 font-light leading-relaxed">{item.description}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Практические инструменты</h2>
        <div className="grid gap-4 md:gap-6">
          {tools.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="block rounded-2xl border border-white/[0.06] bg-white/[0.02] p-5 hover:bg-white/[0.04] transition-colors"
            >
              <div className="text-lg md:text-xl font-bold text-white mb-2">{item.title}</div>
              <p className="text-slate-300 font-light leading-relaxed">{item.description}</p>
            </Link>
          ))}
        </div>
      </section>
    </SeoPageLayout>
  );
}
