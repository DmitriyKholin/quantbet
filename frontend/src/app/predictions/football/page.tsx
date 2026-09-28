import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Прогнозы на футбол — аналитика матчей, ставки и value betting',
  description:
    'Прогнозы на футбол с аналитическим подходом: вероятности исходов, анализ коэффициентов букмекеров, AI-анализ матчей, value betting и поиск ставок с перевесом.',
  alternates: {
    canonical: '/predictions/football',
  },
  openGraph: {
    title: 'Прогнозы на футбол — аналитика матчей, ставки и value betting',
    description:
      'Футбольные прогнозы, анализ матчей, ставки на футбол, value bets и коэффициенты букмекеров.',
    url: '/predictions/football',
  },
};

export default function FootballPredictionsPage() {
  const title = 'Прогнозы на футбол: аналитика матчей и value betting';
  const description =
    'Страница о том, как смотреть на прогнозы на футбол через вероятности, коэффициенты букмекеров, value betting, AI-анализ матчей и betting analytics.';
  const url = 'https://quantbet.ru/predictions/football';

  const faqItems = [
    {
      question: 'QuantBet дает прогнозы на футбол?',
      answer:
        'Да, но в аналитическом формате. Сервис не просто показывает возможный исход, а оценивает вероятность, edge, контекст матча и качество коэффициента.',
    },
    {
      question: 'Чем аналитические прогнозы лучше обычных прогнозов на футбол?',
      answer:
        'Аналитические прогнозы опираются на вероятность, implied probability, fair odds и value betting, а не только на субъективное мнение о матче.',
    },
    {
      question: 'Можно ли использовать QuantBet для ставок на футбол каждый день?',
      answer:
        'Да. Платформа подходит для регулярного анализа матчей, оценки линии букмекеров, поиска value bets и AI-фильтрации риска.',
    },
  ];

  return (
    <SeoPageLayout
      badge="PREDICTIONS / FOOTBALL / ANALYTICS"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Прогнозы на футбол', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />
      <FAQJsonLd items={faqItems} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как смотреть на прогнозы на футбол правильно</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Прогнозы на футбол полезны только тогда, когда они основаны не на эмоциях, а на вероятностях, коэффициентах и контексте матча.
          </p>
          <p>
            В QuantBet футбольные прогнозы рассматриваются как часть betting analytics: система оценивает исходы, сравнивает модель с рынком и показывает, где может быть перевес.
          </p>
          <p>
            То есть здесь прогноз — это не “просто мнение”, а часть data-driven подхода к ставкам на спорт.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что включает хороший прогноз на матч</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Оценку вероятности исхода.</p>
          <p>Сравнение коэффициента букмекера и fair odds.</p>
          <p>Понимание edge и potential value bet.</p>
          <p>AI-анализ состава, травм, мотивации и uncertainty.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: прогнозы на футбол</h2>
        <div className="space-y-5">
          {faqItems.map((item) => (
            <div key={item.question}>
              <h3 className="text-xl font-black text-white mb-2">{item.question}</h3>
              <p className="text-slate-400 font-light leading-relaxed">{item.answer}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/sports/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Ставки на футбол
        </Link>
        {', '}
        <Link href="/analysis/football-matches" className="text-blue-400 hover:text-blue-300 transition-colors">
          Анализ футбольных матчей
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