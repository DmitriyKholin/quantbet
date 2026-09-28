import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Ставки на футбол — анализ матчей, прогнозы и value betting',
  description:
    'Ставки на футбол с аналитическим подходом: прогнозы на матчи, анализ коэффициентов букмекеров, value betting, CLV и AI-анализ футбола.',
  alternates: {
    canonical: '/sports/football',
  },
  openGraph: {
    title: 'Ставки на футбол — анализ матчей, прогнозы и value betting',
    description:
      'Футбольная аналитика, прогнозы на футбол, ставки на матчи, value bets и анализ коэффициентов.',
    url: '/sports/football',
  },
};

export default function SportsFootballPage() {
  return (
    <SeoPageLayout
      badge="SPORTS / FOOTBALL / BETTING ANALYTICS"
      title="Ставки на футбол: анализ матчей, прогнозы и value betting"
      description="Футбол — главный рынок для QuantBet. Здесь объясняем, как анализировать футбольные матчи, как искать ставки с перевесом, как читать коэффициенты букмекеров и зачем использовать AI для оценки риска перед матчем."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему футбол подходит для аналитики ставок</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Футбол — один из самых популярных рынков для ставок на спорт, но одновременно это рынок с высокой конкуренцией и дисперсией.
          </p>
          <p>
            Поэтому обычные прогнозы на футбол без модели и без сравнения коэффициентов часто не дают устойчивого преимущества.
          </p>
          <p>
            QuantBet использует футбольную аналитику, модель вероятностей, AI-анализ матчей и value betting логику, чтобы искать более сильные точки входа.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что важно в ставках на футбол</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Оценка вероятностей исходов, а не просто симпатия к команде.</p>
          <p>Сравнение fair odds и коэффициентов букмекеров.</p>
          <p>Анализ составов, травм, мотивации и news context.</p>
          <p>Понимание edge, implied probability и closing line value.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Ставки на футбол сегодня и анализ матчей</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          Пользователи часто ищут ставки на футбол сегодня, прогнозы на футбол на сегодня и анализ футбольных матчей. В QuantBet эта задача решается через системный подход:
          модельные вероятности, поиск value bets, AI-анализ контекста и контроль риска.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Такой подход полезнее, чем абстрактные «бесплатные прогнозы», потому что показывает не только возможный исход, но и качество цены, вероятность и риски.
        </p>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bets
        </Link>
        {', '}
        <Link href="/features/ai-match-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          AI Match Analysis
        </Link>
        {', '}
        <Link href="/leagues/premier-league" className="text-blue-400 hover:text-blue-300 transition-colors">
          Premier League
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}