import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Футбольная аналитика — статистика, модели и анализ матчей',
  description:
    'Футбольная аналитика QuantBet: статистика, вероятности, модели, анализ матчей, value betting, fair odds и data-driven подход к ставкам на футбол.',
  alternates: {
    canonical: '/analysis/football-analytics',
  },
  openGraph: {
    title: 'Футбольная аналитика — статистика, модели и анализ матчей',
    description:
      'Как использовать футбольную аналитику, статистику и вероятностные модели для оценки матчей и поиска value в линии.',
    url: '/analysis/football-analytics',
  },
};

export default function FootballAnalyticsPage() {
  const title = 'Футбольная аналитика: как использовать данные и модели в ставках';
  const description =
    'Разбираем, что входит в современную футбольную аналитику: статистика, вероятности, модельная оценка матчей, value betting и анализ линии.';
  const url = 'https://quantbet.ru/analysis/football-analytics';

  return (
    <SeoPageLayout
      badge="FOOTBALL ANALYTICS / DATA / MODELS"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Football Analytics', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое футбольная аналитика</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Футбольная аналитика — это системный подход к оценке матчей на основе статистики, моделей вероятности и анализа рыночной линии.
          </p>
          <p>
            Вместо интуитивных прогнозов используются данные: форма команд, качество атаки и защиты, xG, игровые стили, составы и контекст матча.
          </p>
          <p>
            Такой подход помогает не просто выбирать исход, а понимать, насколько коэффициент букмекера соответствует реальной вероятности события.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Какие данные особенно важны</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Для анализа матчей полезны не только результаты, но и underlying metrics: xG, допущенные моменты, удары, качество владения и устойчивость формы.
          </p>
          <p>
            Чем точнее модель оценивает вероятность исхода, тем проще сравнивать fair odds с реальным рынком.
          </p>
          <p>
            Именно здесь и появляется основа для value betting: ваша модель видит событие сильнее, чем это отражено в коэффициенте.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как QuantBet использует футбольную аналитику</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            QuantBet использует data-driven подход: модельную оценку вероятностей, implied probability, fair odds, expected value и CLV tracking.
          </p>
          <p>
            Это позволяет смотреть на футбольные ставки не как на угадывание результата, а как на задачу оценки цены и вероятности.
          </p>
          <p>
            В долгосрочном подходе именно качество оценки вероятности и дисциплина в выборе цены создают устойчивое преимущество.
          </p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/analysis/football-matches" className="text-blue-400 hover:text-blue-300 transition-colors">
          Анализ футбольных матчей
        </Link>
        {', '}
        <Link href="/sports/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Ставки на футбол
        </Link>
        {', '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied probability
        </Link>
        {', '}
        <Link href="/betting/fair-odds" className="text-blue-400 hover:text-blue-300 transition-colors">
          Fair odds
        </Link>
        {', '}
        <Link href="/betting/value-betting" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value betting
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}
