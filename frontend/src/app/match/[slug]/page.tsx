import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { Activity, BarChart3, CalendarDays, LineChart, Sigma, Trophy } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { JsonLd } from '@/components/seo/json-ld';
import { BreadcrumbsJsonLd } from '@/components/seo/structured-data';
import { formatDate, formatOdd, formatPct, getSeoMatch, outcomeName } from '@/lib/seo-api';

export const dynamic = 'force-dynamic';
export const revalidate = 1800;

type PageProps = {
  params: Promise<{ slug: string }>;
};

export async function generateMetadata({ params }: PageProps): Promise<Metadata> {
  const { slug } = await params;
  const page = await getSeoMatch(slug);

  if (!page) {
    return {
      title: { absolute: 'Матч не найден | QuantBet' },
    };
  }

  const title = `${page.match_name}: вероятности модели, fair odds и value`;
  const description = `Автоматический анализ матча ${page.match_name}: вероятность модели, справедливые коэффициенты, рынок, движение линии, xG и объяснение простыми словами.`;

  return {
    title,
    description,
    alternates: {
      canonical: `/match/${slug}`,
    },
    openGraph: {
      title,
      description,
      url: `/match/${slug}`,
      type: 'article',
    },
  };
}

function MetricCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub?: string;
}) {
  return (
    <div className="rounded-3xl border border-white/[0.05] bg-white/[0.03] p-5">
      <div className="text-[10px] uppercase tracking-widest text-slate-500 font-bold mb-2">{label}</div>
      <div className="text-2xl md:text-3xl font-black text-white tracking-tight">{value}</div>
      {sub && <div className="text-sm text-slate-400 mt-2 font-light">{sub}</div>}
    </div>
  );
}

export default async function MatchSeoPage({ params }: PageProps) {
  const { slug } = await params;
  const page = await getSeoMatch(slug);

  if (!page) {
    notFound();
  }

  const title = `${page.match_name}: модельный разбор`;
  const description =
    'Вероятности модели, fair odds, рыночные коэффициенты, наличие value, движение линии, xG и простое объяснение результата расчета.';

  const outcomes = ['home', 'draw', 'away'] as const;

  return (
    <SeoPageLayout badge="PROGRAMMATIC SEO / MATCH ANALYSIS" title={title} description={description}>
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'SportsEvent',
          name: page.match_name,
          startDate: page.match_date,
          sport: 'Football',
          eventAttendanceMode: 'https://schema.org/OfflineEventAttendanceMode',
          organizer: {
            '@type': 'Organization',
            name: 'QuantBet',
            url: 'https://quantbet.ru',
          },
        }}
      />
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru' },
          { name: 'Прогнозы на футбол', url: 'https://quantbet.ru/predictions/football' },
          { name: page.match_name, url: `https://quantbet.ru/match/${slug}` },
        ]}
      />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <div className="grid lg:grid-cols-3 gap-4 md:gap-6">
          <MetricCard label="Матч" value={page.match_name} sub={page.league_name || 'Football'} />
          <MetricCard label="Дата" value={formatDate(page.match_date)} />
          <MetricCard
            label="Лучший value-кандидат"
            value={page.best_value?.has_value ? `${page.best_value.label} / +${page.best_value.edge_pct}%` : 'Value не найдено'}
            sub={page.best_value?.has_value ? 'Положительный edge по модели' : 'Рынок близок к справедливой цене'}
          />
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <div className="flex items-center gap-3 mb-6">
          <Sigma className="text-blue-400" size={24} />
          <h2 className="text-2xl md:text-3xl font-black text-white">Модель vs рынок</h2>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full min-w-[720px] text-left">
            <thead>
              <tr className="text-[10px] uppercase tracking-widest text-slate-500 border-b border-white/[0.05]">
                <th className="py-3 pr-4">Исход</th>
                <th className="py-3 px-4">Вероятность модели</th>
                <th className="py-3 px-4">Fair odds</th>
                <th className="py-3 px-4">Коэффициент рынка</th>
                <th className="py-3 px-4">Edge</th>
                <th className="py-3 pl-4">Value</th>
              </tr>
            </thead>
            <tbody>
              {outcomes.map((key) => {
                const flag = page.value_flags?.[key];
                return (
                  <tr key={key} className="border-b border-white/[0.04] text-sm md:text-base">
                    <td className="py-4 pr-4 font-black text-white">{outcomeName(key)}</td>
                    <td className="py-4 px-4 text-slate-300">{formatPct(page.probabilities?.[key])}</td>
                    <td className="py-4 px-4 text-slate-300">{formatOdd(page.fair_odds?.[key])}</td>
                    <td className="py-4 px-4 text-slate-300">{formatOdd(page.market_odds?.[key])}</td>
                    <td className={flag?.has_value ? 'py-4 px-4 text-emerald-400 font-black' : 'py-4 px-4 text-slate-400'}>
                      {flag?.edge_pct === undefined || flag.edge_pct === null ? '—' : `${flag.edge_pct > 0 ? '+' : ''}${flag.edge_pct.toFixed(2)}%`}
                    </td>
                    <td className="py-4 pl-4">
                      <span className={flag?.has_value ? 'rounded-full bg-emerald-500/10 border border-emerald-500/20 px-3 py-1 text-emerald-300 text-xs font-bold' : 'rounded-full bg-white/[0.03] border border-white/[0.05] px-3 py-1 text-slate-400 text-xs font-bold'}>
                        {flag?.has_value ? 'Есть value' : 'Нет value'}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Activity className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">xG-профиль</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            {page.home_team}: <span className="text-white font-bold">{page.xg?.home?.toFixed(2) ?? '—'}</span>, {page.away_team}:{' '}
            <span className="text-white font-bold">{page.xg?.away?.toFixed(2) ?? '—'}</span>. Общий xG:{' '}
            <span className="text-white font-bold">{page.xg?.total?.toFixed(2) ?? '—'}</span>.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Trophy className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Форма / сила</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Индекс хозяев: <span className="text-white font-bold">{page.form?.home_strength ?? '—'}</span>, индекс гостей:{' '}
            <span className="text-white font-bold">{page.form?.away_strength ?? '—'}</span>.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <CalendarDays className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Календарь</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Матч запланирован на <span className="text-white font-bold">{formatDate(page.match_date)}</span>. Контекст обновляется по мере обновления линии.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <div className="flex items-center gap-3 mb-6">
          <LineChart className="text-emerald-400" size={24} />
          <h2 className="text-2xl md:text-3xl font-black text-white">Движение линии</h2>
        </div>

        {page.line_movement && page.line_movement.length > 0 ? (
          <div className="space-y-3">
            {page.line_movement.slice(-8).map((point, index) => (
              <div key={`${point.created_at}-${index}`} className="rounded-2xl border border-white/[0.05] bg-white/[0.02] p-4 grid md:grid-cols-5 gap-3 text-sm">
                <div className="text-slate-400">{formatDate(point.created_at)}</div>
                <div className="text-slate-300">{point.bookmaker || 'market'}</div>
                <div className="text-white font-bold">П1 {formatOdd(point.home)}</div>
                <div className="text-white font-bold">X {formatOdd(point.draw)}</div>
                <div className="text-white font-bold">П2 {formatOdd(point.away)}</div>
              </div>
            ))}
          </div>
        ) : (
          <p className="text-slate-400 font-light leading-relaxed">
            История движения линии пока недоступна публично. Когда появятся несколько снапшотов odds, блок начнет показывать изменение цены.
          </p>
        )}
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <div className="flex items-center gap-3 mb-4">
          <BarChart3 className="text-blue-400" size={24} />
          <h2 className="text-2xl md:text-3xl font-black text-white">Объяснение простыми словами</h2>
        </div>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          {page.plain_explanation}
        </p>
        <p className="text-slate-500 text-sm mt-5 font-light">
          {page.model_history?.source_note}
        </p>
      </section>

      {page.related_breakdowns && page.related_breakdowns.length > 0 && (
        <section className="glass rounded-[2rem] p-6 md:p-10 border border-cyan-500/20 bg-cyan-900/10">
          <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Связанные разборы от AI-редакции</h2>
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

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Связанные страницы</h2>
        <div className="flex flex-wrap gap-3">
          <Link href={`/team/${String(page.home_team).toLowerCase().replace(/[^a-z0-9а-яё]+/gi, '-')}/value-bets`} className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            {page.home_team}: value bets
          </Link>
          <Link href={`/team/${String(page.away_team).toLowerCase().replace(/[^a-z0-9а-яё]+/gi, '-')}/value-bets`} className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            {page.away_team}: value bets
          </Link>
          {page.league_slug && (
            <Link href={`/league/${page.league_slug}/odds-movement`} className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
              {page.league_name}: odds movement
            </Link>
          )}
        </div>
      </section>
    </SeoPageLayout>
  );
}