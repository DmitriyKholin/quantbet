import type { Metadata } from 'next';
import Link from 'next/link';
import { Activity, Sigma, Target } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { JsonLd } from '@/components/seo/json-ld';
import { formatDate, formatOdd, formatPct, getTeamSeoPage } from '@/lib/seo-api';

export const dynamic = 'force-dynamic';
export const revalidate = 1800;

type PageProps = {
  params: Promise<{ teamSlug: string }>;
};

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { teamSlug } = await params;
  const page = await getTeamSeoPage(teamSlug);
  const title = page?.title || `${teamSlug.replaceAll('-', ' ')} value bets`;
  const description =
    page?.description ||
    'Автоматическая страница команды: value bets, вероятности модели, fair odds и сравнение с рынком.';

  return {
    title: `${title}`,
    description,
    alternates: {
      canonical: `/team/${teamSlug}/value-bets`,
    },
    openGraph: {
      title: `${title}`,
      description,
      url: `/team/${teamSlug}/value-bets`,
    },
  };
}

export default async function TeamValueBetsPage({ params }: PageProps) {
  const { teamSlug } = await params;
  const page = await getTeamSeoPage(teamSlug);

  const teamName = page?.team_name || teamSlug.replaceAll('-', ' ');
  const matches = page?.matches || [];

  return (
    <SeoPageLayout
      badge="PROGRAMMATIC SEO / TEAM VALUE BETS"
      title={`${teamName}: value bets`}
      description="Автоматический разбор команды: вероятности модели, справедливые коэффициенты, рыночные odds и потенциальные value-ситуации."
    >
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'SportsTeam',
          name: teamName,
          url: `https://quantbet.ru/team/${teamSlug}/value-bets`,
        }}
      />

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Target className="text-blue-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">{page?.summary?.matches_count ?? 0}</div>
          <p className="text-slate-400 font-light mt-2">Матчей найдено в текущей линии</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Sigma className="text-emerald-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">{page?.summary?.value_candidates ?? 0}</div>
          <p className="text-slate-400 font-light mt-2">Потенциальных value-кандидатов</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Activity className="text-cyan-400 mb-4" size={24} />
          <div className="text-3xl font-black text-white">1X2</div>
          <p className="text-slate-400 font-light mt-2">Основной рынок для публичного сравнения</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Ближайшие матчи и value</h2>

        {matches.length > 0 ? (
          <div className="space-y-4">
            {matches.map((match) => (
              <Link
                href={`/match/${match.slug}`}
                key={match.slug}
                className="block rounded-3xl border border-white/[0.05] bg-white/[0.02] p-5 hover:bg-white/[0.04] hover:border-blue-500/20 transition-all"
              >
                <div className="flex flex-col md:flex-row md:items-start md:justify-between gap-4">
                  <div>
                    <h3 className="text-xl font-black text-white mb-2">{match.match_name}</h3>
                    <p className="text-sm text-slate-400">{match.league_name || 'Football'} · {formatDate(match.match_date)}</p>
                  </div>
                  <div className={match.best_value?.has_value ? 'rounded-2xl border border-emerald-500/20 bg-emerald-500/10 px-4 py-3 text-emerald-300 font-bold text-sm' : 'rounded-2xl border border-white/[0.05] bg-white/[0.03] px-4 py-3 text-slate-400 font-bold text-sm'}>
                    {match.best_value?.has_value ? `Value: ${match.best_value.label} / +${match.best_value.edge_pct}%` : 'Value не найдено'}
                  </div>
                </div>

                <div className="grid md:grid-cols-3 gap-3 mt-5 text-sm">
                  <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-4">
                    <div className="text-slate-500 text-xs uppercase tracking-widest font-bold mb-1">П1</div>
                    <div className="text-white font-black">{formatPct(match.probabilities.home)} / {formatOdd(match.market_odds.home)}</div>
                  </div>
                  <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-4">
                    <div className="text-slate-500 text-xs uppercase tracking-widest font-bold mb-1">X</div>
                    <div className="text-white font-black">{formatPct(match.probabilities.draw)} / {formatOdd(match.market_odds.draw)}</div>
                  </div>
                  <div className="rounded-2xl bg-[#0a0f1a] border border-white/[0.05] p-4">
                    <div className="text-slate-500 text-xs uppercase tracking-widest font-bold mb-1">П2</div>
                    <div className="text-white font-black">{formatPct(match.probabilities.away)} / {formatOdd(match.market_odds.away)}</div>
                  </div>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <p className="text-slate-400 font-light leading-relaxed">
            Сейчас по этой команде нет матчей в публичной линии. Страница останется доступной и обновится автоматически, когда появятся новые данные.
          </p>
        )}
      </section>

      {page?.related_breakdowns && page.related_breakdowns.length > 0 && (
        <section className="glass rounded-[2rem] p-6 md:p-10 border border-cyan-500/20 bg-cyan-900/10">
          <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Новости и разборы команды</h2>
          <div className="grid md:grid-cols-3 gap-4">
            {page.related_breakdowns.map((br) => (
              <Link 
                href={`/breakdowns/${br.slug}`} 
                key={br.slug}
                className="block rounded-2xl border border-white/[0.05] bg-black/40 p-5 hover:border-cyan-400/40 hover:bg-cyan-500/10 transition-all group"
              >
                <div className="text-xs text-slate-500 mb-2">{formatDate(br.created_at)}</div>
                <h3 className="text-lg font-black text-white group-hover:text-cyan-300 transition-colors leading-tight">
                  {br.title}
                </h3>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как читать эту страницу</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Мы сравниваем вероятность модели QuantBet со справедливым коэффициентом и текущим рынком. Если модельная вероятность выше вероятности, заложенной в odds, появляется потенциальный value. Это не гарантия исхода, а математический сигнал.
        </p>
      </section>
    </SeoPageLayout>
  );
}