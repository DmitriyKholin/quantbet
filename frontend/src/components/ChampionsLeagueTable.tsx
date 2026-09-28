import { getChampionsLeagueTableWidget } from '@/lib/tournamentWidgets';

export default async function ChampionsLeagueTable() {
  const data = await getChampionsLeagueTableWidget();

  if (!data) {
    return null;
  }

  const standings = data.standings || [];
  const stages = data.stages?.length
    ? data.stages
    : [{ title: data.stage_title || 'Плей-офф', matches: data.matches || [] }];

  return (
    <section className="mt-10 rounded-3xl border border-white/10 bg-white/[0.035] p-5 sm:p-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="text-xs font-bold uppercase tracking-[0.22em] text-emerald-300">
            {data.competition || 'UEFA Champions League'}
          </div>
          <h2 className="mt-2 text-2xl font-black text-white">
            {data.title || 'Турнирная таблица и плей-офф Лиги чемпионов'}
          </h2>
          {data.updated_at ? (
            <p className="mt-2 text-xs text-slate-500">
              Обновлено: {new Date(data.updated_at).toLocaleString('ru-RU')}
              {data.source ? ` · источник: ${data.source}` : ''}
            </p>
          ) : null}
        </div>
      </div>

      <div className="mt-6 rounded-2xl border border-white/10 bg-black/20 p-4">
        <h3 className="text-lg font-black text-white">
          {data.stage_title || 'Плей-офф'}
        </h3>
          {data.winner ? (
            <div className="mb-5 rounded-md border border-emerald-400/35 bg-emerald-400/10 px-5 py-4">
              <div className="text-xs font-black uppercase tracking-[0.18em] text-emerald-300">
                {data.winner.label || `${data.winner.team} WINNER`}
              </div>
              <div className="mt-2 text-xl font-black text-white">
                {data.winner.title || `${data.winner.team} — победитель Лиги чемпионов`}
              </div>
              {data.winner.subtitle ? (
                <div className="mt-1 text-sm text-slate-300">{data.winner.subtitle}</div>
              ) : null}
            </div>
          ) : null}

        <div className="mt-4 space-y-5">
          {stages.map((stage) => (
            <div key={stage.title}>
              <h4 className="text-sm font-black uppercase tracking-[0.16em] text-emerald-300">
                {stage.title}
              </h4>
              <div className="mt-3 grid gap-3 md:grid-cols-2">
                {stage.matches.map((match) => (
                  <div
                    key={`${stage.title}-${match.date}-${match.home}-${match.away}`}
                    className="rounded-2xl border border-white/10 bg-white/[0.04] p-4"
                  >
                    <div className="text-xs font-bold text-slate-500">{match.date}</div>
                    <div className="mt-3 grid grid-cols-[1fr_auto_1fr] items-center gap-3 text-sm">
                      <div className="font-black text-white">{match.home}</div>
                      <div className="flex flex-col items-center gap-1">
                        <div className="rounded-lg bg-white/10 px-3 py-1 font-black text-slate-200">
                          {match.score}
                        </div>
                        {match.note ? (
                          <div className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                            {match.note}
                          </div>
                        ) : null}
                      </div>
                      <div className="text-right font-black text-white">{match.away}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="mt-6 overflow-hidden rounded-2xl border border-white/10 bg-black/20">
        <div className="border-b border-white/10 bg-white/[0.04] px-4 py-3">
          <h3 className="text-lg font-black text-white">
            {data.standings_title || 'Общий этап'}
          </h3>
        </div>

        <div className="overflow-x-auto">
          <table className="min-w-[760px] w-full text-left text-sm">
            <thead className="border-b border-white/10 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-3 py-3">#</th>
                <th className="px-3 py-3">Команда</th>
                <th className="px-3 py-3 text-center">И</th>
                <th className="px-3 py-3 text-center">В</th>
                <th className="px-3 py-3 text-center">Н</th>
                <th className="px-3 py-3 text-center">П</th>
                <th className="px-3 py-3 text-center">З</th>
                <th className="px-3 py-3 text-center">П</th>
                <th className="px-3 py-3 text-center">+/-</th>
                <th className="px-3 py-3 text-center">О</th>
              </tr>
            </thead>

            <tbody>
              {standings.map((row) => (
                <tr key={`${row.pos}-${row.team}`} className="border-b border-white/5 last:border-b-0">
                  <td className="px-3 py-3 font-bold text-slate-500">{row.pos}</td>
                  <td className="px-3 py-3 font-black text-white">{row.team}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.p}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.w}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.d}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.l}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.gf}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.ga}</td>
                  <td className="px-3 py-3 text-center text-slate-300">{row.gd}</td>
                  <td className="px-3 py-3 text-center font-black text-emerald-300">{row.pts}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </section>
  );
}
