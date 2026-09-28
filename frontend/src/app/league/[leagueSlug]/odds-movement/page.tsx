import type { Metadata } from 'next';
import Link from 'next/link';
import { LineChart, Sigma, Trophy } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { JsonLd } from '@/components/seo/json-ld';
import { formatDate, formatOdd, getLeagueSeoPage } from '@/lib/seo-api';

export const dynamic = 'force-dynamic';
export const revalidate = 1800;

type PageProps = {
  params: Promise<{ leagueSlug: string }>;
};

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { leagueSlug } = await params;
  const page = await getLeagueSeoPage(leagueSlug);
  const title = page?.title || `${leagueSlug.replaceAll('-', ' ')} odds movement`;
  const description =
    page?.description ||
    'Автоматическая страница лиги: движение линии, вероятности модели, fair odds и value-кандидаты.';

  return {
    title: `${title}`,
    description,
    alternates: {
      canonical: `/league/${leagueSlug}/odds-movement`,
    },
    openGraph: {
      title: `${title}`,
      description,
      url: `/league/${leagueSlug}/odds-movement`,
    },
  };
}

export default async function LeagueOddsMovementPage({ params }: PageProps) {
  const { leagueSlug } = await params;
  const page = await getLeagueSeoPage(leagueSlug);
  const leagueName = page?.league_name || leagueSlug.replaceAll('-', ' ');
  const matches = page?.matches || [];

  return (
    <SeoPageLayout
      badge="PROGRAMMATIC SEO / LEAGUE ODDS MOVEMENT"
      title={`${leagueName}: odds movement`}
      description="Автоматический мониторинг линии по лиге: рыночные коэффициенты, модельные вероятности, fair odds и возможные value-сдвиги."
    >
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'SportsOrganization',
          name: leagueName,
          url: `https://quantbet.ru/league/${leagueSlug}/odds-movement`,
        }}
      />

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Trophy className="text-blue-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">{matches.length}</div>
          <p className="text-slate-400 font-light mt-2">Матчей в публичной выборке</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Sigma className="text-emerald-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">{page?.summary?.value_candidates ?? 0}</div>
          <p className="text-slate-400 font-light mt-2">Value-кандидатов</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <LineChart className="text-cyan-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">Live</div>
          <p className="text-slate-400 font-light mt-2">Обновление при обновлении предиктов</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Матчи лиги</h2>

        {matches.length > 0 ? (
          <div className="space-y-4">
            {matches.map((match) => (
              <Link
                href={`/match/${match.slug}`}
                key={match.slug}
                className="block rounded-3xl border border-white/[0.05] bg-white/[0.02] p-5 hover:bg-white/[0.04] hover:border-blue-500/20 transition-all"
              >
                <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
                  <div>
                    <h3 className="text-xl font-black text-white mb-2">{match.match_name}</h3>
                    <p className="text-sm text-slate-400">{formatDate(match.match_date)}</p>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-sm min-w-[260px]">
                    <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-3 text-center">
                      <div className="text-slate-500 text-[10px] uppercase tracking-widest font-bold">П1</div>
                      <div className="text-white font-black">{formatOdd(match.market_odds.home)}</div>
                    </div>
                    <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-3 text-center">
                      <div className="text-slate-500 text-[10px] uppercase tracking-widest font-bold">X</div>
                      <div className="text-white font-black">{formatOdd(match.market_odds.draw)}</div>
                    </div>
                    <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-3 text-center">
                      <div className="text-slate-500 text-[10px] uppercase tracking-widest font-bold">П2</div>
                      <div className="text-white font-black">{formatOdd(match.market_odds.away)}</div>
                    </div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <p className="text-slate-400 font-light leading-relaxed">
            Сейчас по этой лиге нет матчей в публичной линии. Страница обновится автоматически после появления новых предиктов.
          </p>
        )}
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое odds movement</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Движение линии показывает, как рынок переоценивает вероятности перед матчем. Если коэффициент падает, рынок усиливает вероятность исхода. Если растет — ослабляет. QuantBet сравнивает эти изменения с собственной модельной оценкой и ищет расхождения.
        </p>
      </section>
    </SeoPageLayout>
  );
}
