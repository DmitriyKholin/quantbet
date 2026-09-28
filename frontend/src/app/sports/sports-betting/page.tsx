import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Ставки на спорт — аналитика, вероятности и value betting',
  description:
    'Ставки на спорт с data-driven подходом: анализ коэффициентов, implied probability, fair odds, value betting, CLV tracking и betting analytics.',
  alternates: {
    canonical: '/sports/sports-betting',
  },
  openGraph: {
    title: 'Ставки на спорт — аналитика, вероятности и value betting',
    description:
      'Как использовать аналитику, probability, fair odds и expected value в ставках на спорт.',
    url: '/sports/sports-betting',
  },
};

export default function SportsBettingPage() {
  const title = 'Ставки на спорт: как использовать аналитику, probability и value betting';
  const description =
    'Объясняем, как устроен аналитический подход к ставкам на спорт: вероятность, коэффициенты, fair odds, expected value и контроль качества через CLV.';
  const url = 'https://quantbet.ru/sports/sports-betting';

  return (
    <SeoPageLayout
      badge="SPORTS BETTING / ANALYTICS / VALUE"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Sports Betting', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что значит аналитический подход к ставкам на спорт</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Ставки на спорт можно рассматривать не как угадывание исходов, а как оценку вероятности события и качества цены на рынке.
          </p>
          <p>
            Ключевой вопрос — соответствует ли коэффициент букмекера вашей модельной оценке или рынок недооценивает вероятность исхода.
          </p>
          <p>
            Именно поэтому в аналитическом подходе используют implied probability, fair odds, expected value и closing line value.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Какие метрики важны в betting analytics</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Базовые величины — это вероятность события, коэффициент букмекера, implied probability рынка и справедливый коэффициент.
          </p>
          <p>
            После этого оценивают expected value и betting edge. Если рынок даёт цену выше fair odds, ставка может иметь value.
          </p>
          <p>
            Для контроля качества решений полезно отслеживать CLV — насколько часто вы берёте цену лучше линии закрытия.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему футбольные рынки особенно удобны для моделей</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Футбол даёт большой объём данных, развитый рынок и достаточно стабильные паттерны для вероятностного анализа.
          </p>
          <p>
            Поэтому футбольные матчи часто становятся основой для системного подхода к value betting и оценке рыночной эффективности.
          </p>
          <p>
            QuantBet использует именно такой подход: анализ матчей, расчёт вероятностей, сравнение с линией и проверку качества решений через CLV.
          </p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/sports/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Ставки на футбол
        </Link>
        {', '}
        <Link href="/analysis/football-analytics" className="text-blue-400 hover:text-blue-300 transition-colors">
          Футбольная аналитика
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
        <Link href="/betting/closing-line-value" className="text-blue-400 hover:text-blue-300 transition-colors">
          Closing Line Value
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}
