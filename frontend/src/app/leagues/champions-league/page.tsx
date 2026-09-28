import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Champions League — ставки, прогнозы и аналитика Лиги чемпионов',
  description:
    'Ставки на Лигу чемпионов: прогнозы, анализ матчей Champions League, коэффициенты букмекеров, value betting, AI-анализ и betting analytics.',
  alternates: {
    canonical: '/leagues/champions-league',
  },
  openGraph: {
    title: 'Champions League — ставки, прогнозы и аналитика Лиги чемпионов',
    description:
      'Анализ матчей Лиги чемпионов, ставки на футбол, прогнозы, value bets и AI match analysis.',
    url: '/leagues/champions-league',
  },
};

export default function ChampionsLeaguePage() {
  return (
    <SeoPageLayout
      badge="LEAGUES / CHAMPIONS LEAGUE / UCL"
      title="Champions League: ставки, прогнозы и аналитика матчей"
      description="Лига чемпионов — турнир, где особенно важны контекст, ротация, мотивация и движение линии. Эта страница объясняет, как подходить к анализу матчей Champions League через value betting, AI-анализ и оценку коэффициентов."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Особенности ставок на Лигу чемпионов</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Матчи Champions League часто сопровождаются сильным новостным фоном, изменением составов и повышенным вниманием рынка.
          </p>
          <p>
            Из-за этого обычные прогнозы на Лигу чемпионов без оценки риска и коэффициентов могут быть недостаточными.
          </p>
          <p>
            Более надежный подход — это сравнивать рыночную линию с моделью, искать value bets и учитывать контекст через AI match analysis.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что важно учитывать</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Нагрузку календаря и ротацию в национальном чемпионате.</p>
          <p>Подтвержденные составы и injuries risk.</p>
          <p>Расхождение implied probability и model probability.</p>
          <p>Potential CLV и качество точки входа в рынок.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/sports/football" className="text-blue-400 hover:text-blue-300 transition-colors">
          Ставки на футбол
        </Link>
        {', '}
        <Link href="/features/ai-match-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          AI Match Analysis
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}