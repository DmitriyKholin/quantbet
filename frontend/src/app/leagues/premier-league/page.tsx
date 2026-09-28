import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Premier League — ставки, прогнозы и аналитика матчей АПЛ',
  description:
    'Аналитика матчей Premier League: ставки на АПЛ, прогнозы, value betting, анализ коэффициентов, CLV и AI-оценка риска матчей английской Премьер-лиги.',
  alternates: {
    canonical: '/leagues/premier-league',
  },
  openGraph: {
    title: 'Premier League — ставки, прогнозы и аналитика матчей АПЛ',
    description:
      'Ставки на АПЛ, прогнозы на Premier League, value betting и анализ коэффициентов букмекеров.',
    url: '/leagues/premier-league',
  },
};

export default function PremierLeaguePage() {
  return (
    <SeoPageLayout
      badge="LEAGUES / PREMIER LEAGUE / EPL"
      title="Premier League: ставки, прогнозы и аналитика матчей АПЛ"
      description="Premier League — одна из самых популярных лиг для ставок на футбол. Здесь рассказываем, как анализировать матчи АПЛ, смотреть коэффициенты букмекеров, искать value bets и использовать AI match analysis для повышения качества решений."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему Premier League интересна для ставок</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Английская Премьер-лига — один из самых ликвидных футбольных рынков, где пользователи часто ищут прогнозы на АПЛ, ставки на Premier League и анализ матчей.
          </p>
          <p>
            В то же время высокая популярность лиги делает ее сложной: линия часто эффективна, а значит особенно важны точные model probabilities, context analysis и поиск небольших, но реальных edge.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что смотреть в матчах АПЛ</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Форма команды и ротация состава.</p>
          <p>Травмы и доступность ключевых игроков.</p>
          <p>Движение линии и расхождение model vs market.</p>
          <p>Признаки value bet в коэффициентах букмекеров.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/sports/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Ставки на футбол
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