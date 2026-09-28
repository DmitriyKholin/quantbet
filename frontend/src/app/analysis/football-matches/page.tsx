import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Анализ футбольных матчей — вероятности, коэффициенты и AI-контекст',
  description:
    'Анализ футбольных матчей через вероятности, коэффициенты букмекеров, AI-контекст, injuries risk, uncertainty, value betting и betting analytics.',
  alternates: {
    canonical: '/analysis/football-matches',
  },
  openGraph: {
    title: 'Анализ футбольных матчей — вероятности, коэффициенты и AI-контекст',
    description:
      'Футбольная аналитика матчей: коэффициенты, вероятности, AI-анализ, value bets и контекст.',
    url: '/analysis/football-matches',
  },
};

export default function FootballMatchesAnalysisPage() {
  const title = 'Анализ футбольных матчей: вероятности, коэффициенты и AI';
  const description =
    'Подробная страница о том, как анализировать футбольные матчи через вероятности, линию букмекера, контекст и value betting.';
  const url = 'https://quantbet.ru/analysis/football-matches';

  return (
    <SeoPageLayout
      badge="ANALYSIS / FOOTBALL / MATCHES"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Анализ футбольных матчей', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что включает анализ футбольного матча</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Полноценный анализ футбольного матча должен включать не только статистику команды, но и вероятности исходов, коэффициенты букмекеров, контекст состава и рыночное движение линии.
          </p>
          <p>
            QuantBet объединяет эти слои и помогает превращать футбольную аналитику в практический инструмент для ставок на спорт.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Ключевые элементы анализа</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Модельные вероятности исходов.</p>
          <p>Сравнение market odds и fair odds.</p>
          <p>Edge by outcome и divergence model vs market.</p>
          <p>AI-анализ состава, травм, uncertainty и confidence.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/predictions/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Прогнозы на футбол
        </Link>
        {', '}
        <Link href="/features/ai-match-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          AI Match Analysis
        </Link>
        {', '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bets
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}