'use client';

import { useMemo, useState } from 'react';
import type {
  WorldCupGroupsWidget,
  WorldCupPlayoffMatch,
  WorldCupPlayoffWidget,
} from '@/lib/tournamentWidgets';

type Props = {
  groupsData: WorldCupGroupsWidget;
  playoffData: WorldCupPlayoffWidget | null;
  initialTab?: 'groups' | 'playoff';
};

function formatUpdatedAt(value?: string | null) {
  if (!value) return null;

  try {
    return new Date(value).toLocaleString('ru-RU');
  } catch {
    return value;
  }
}

function statusLabel(status?: string) {
  if (status === 'finished') return 'Завершён';
  if (status === 'live') return 'Live';
  return 'Ожидается';
}

function statusClass(status?: string) {
  if (status === 'finished') return 'border-emerald-400/30 bg-emerald-400/10 text-emerald-300';
  if (status === 'live') return 'border-red-400/30 bg-red-400/10 text-red-300';
  return 'border-white/10 bg-white/5 text-slate-300';
}

function TeamLine({
  name,
  score,
  winner,
}: {
  name?: string;
  score?: string;
  winner?: boolean;
}) {
  return (
    <div className={`flex items-center justify-between gap-3 rounded-xl px-3 py-2 ${winner ? 'bg-emerald-400/10 text-white' : 'bg-white/[0.035] text-slate-300'}`}>
      <span className="min-w-0 truncate font-black">{name || 'Команда будет определена'}</span>
      <span className={`shrink-0 font-black ${winner ? 'text-emerald-300' : 'text-slate-400'}`}>
        {score || '—'}
      </span>
    </div>
  );
}

function splitScore(score?: string): [string, string] {
  if (!score || score === '-') return ['—', '—'];
  const normalized = score.replace('-', '–');
  const parts = normalized.split('–').map((item) => item.trim());
  return [parts[0] || '—', parts[1] || '—'];
}

function PlayoffCard({ match }: { match: WorldCupPlayoffMatch }) {
  const [homeScore, awayScore] = splitScore(match.score);
  const homeWinner = Boolean(match.winner && match.home && match.winner === match.home);
  const awayWinner = Boolean(match.winner && match.away && match.winner === match.away);

  return (
    <article className="w-full min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-black/20 p-4 shadow-2xl shadow-black/10">
      <div className="mb-3 flex min-w-0 items-center justify-between gap-3">
        <div className="min-w-0 truncate text-xs font-bold text-slate-500">{match.date || 'Дата уточняется'}</div>
        <span className={`rounded-full border px-2.5 py-1 text-[11px] font-black uppercase tracking-wide ${statusClass(match.status)}`}>
          {statusLabel(match.status)}
        </span>
      </div>

      <div className="space-y-2">
        <TeamLine name={match.home} score={homeScore} winner={homeWinner} />
        <TeamLine name={match.away} score={awayScore} winner={awayWinner} />
      </div>

      {match.note ? (
        <p className="mt-3 text-xs leading-5 text-slate-500">{match.note}</p>
      ) : null}
    </article>
  );
}

export default function WorldCup2026GroupsClient({ groupsData, playoffData, initialTab = 'groups' }: Props) {
  const [activeTab, setActiveTab] = useState<'groups' | 'playoff'>(initialTab);

  const groups = groupsData.groups || [];
  const stages = playoffData?.stages || [];
  const hasPlayoffMatches = useMemo(
    () => stages.some((stage) => Array.isArray(stage.matches) && stage.matches.length > 0),
    [stages],
  );


  return (
    <section className="w-full min-w-0 overflow-hidden rounded-3xl border border-white/10 bg-white/[0.035] p-4 sm:p-6">
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setActiveTab('groups')}
          className={`rounded-xl px-4 py-2 text-sm font-black transition ${
            activeTab === 'groups'
              ? 'bg-emerald-400 text-slate-950'
              : 'border border-white/10 bg-white/5 text-slate-300 hover:bg-white/10'
          }`}
        >
          Групповой турнир
        </button>

        <button
          type="button"
          onClick={() => setActiveTab('playoff')}
          className={`rounded-xl px-4 py-2 text-sm font-black transition ${
            activeTab === 'playoff'
              ? 'bg-emerald-400 text-slate-950'
              : 'border border-white/10 bg-white/5 text-slate-300 hover:bg-white/10'
          }`}
        >
          Плей-офф
        </button>
      </div>

      <div className="mt-5 min-w-0">
        <h2 className="text-2xl font-black text-white">
          {activeTab === 'groups'
            ? groupsData.title || 'Группы ЧМ-2026'
            : playoffData?.title || 'Плей-офф ЧМ-2026'}
        </h2>

        {activeTab === 'groups' && groupsData.subtitle ? (
          <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">
            {groupsData.subtitle}
          </p>
        ) : null}


      </div>

      {activeTab === 'groups' ? (
        <div className="mt-5 grid min-w-0 grid-cols-1 gap-5 xl:grid-cols-2">
          {groups.map((group) => (
            <article key={group.name} className="w-full min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-black/20">
              <div className="border-b border-white/10 bg-white/[0.04] px-4 py-3">
                <h3 className="text-lg font-black text-white">{group.name}</h3>
              </div>

              <div className="overflow-x-auto">
                <table className="min-w-[720px] w-full text-left text-sm">
                  <thead className="border-b border-white/10 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-3 py-3">#</th>
                      <th className="px-3 py-3">Команда</th>
                      <th className="px-3 py-3 text-center">1</th>
                      <th className="px-3 py-3 text-center">2</th>
                      <th className="px-3 py-3 text-center">3</th>
                      <th className="px-3 py-3 text-center">И</th>
                      <th className="px-3 py-3 text-center">В</th>
                      <th className="px-3 py-3 text-center">Н</th>
                      <th className="px-3 py-3 text-center">П</th>
                      <th className="px-3 py-3 text-center">Мячи</th>
                      <th className="px-3 py-3 text-center">О</th>
                      <th className="px-3 py-3 text-center">% очков</th>
                    </tr>
                  </thead>

                  <tbody>
                    {group.teams.map((team, index) => (
                      <tr key={`${group.name}-${team.name}`} className="border-b border-white/5 last:border-b-0">
                        <td className="px-3 py-3 font-bold text-slate-500">{index + 1}</td>
                        <td className="px-3 py-3 font-black text-white">
                          <span className="inline-flex items-center gap-2">
                            <img
                              src={team.flag || '/flags/unknown.svg'}
                              alt={`Флаг: ${team.name}`}
                              width={24}
                              height={18}
                              loading="lazy"
                              decoding="async"
                              className="h-4 w-6 shrink-0 rounded-[2px] object-cover shadow-sm ring-1 ring-white/15"
                            />
                            <span>{team.name}</span>
                          </span>
                        </td>
                        <td className="px-3 py-3 text-center text-slate-300">{team.dates?.[0] || '—'}</td>
                        <td className="px-3 py-3 text-center text-slate-300">{team.dates?.[1] || '—'}</td>
                        <td className="px-3 py-3 text-center text-slate-300">{team.dates?.[2] || '—'}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.played ?? 0}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.wins ?? 0}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.draws ?? 0}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.losses ?? 0}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.goals || '0-0'}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.points ?? 0}</td>
                        <td className="px-3 py-3 text-center text-slate-400">{team.points_pct || '0.0'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="mt-5 min-w-0">
          {hasPlayoffMatches ? (
            <div className="grid min-w-0 grid-cols-1 gap-5 lg:grid-cols-2 xl:grid-cols-3">
              {stages.map((stage) => (
                <section key={stage.title} className="w-full min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.025] p-4">
                  <h3 className="mb-4 text-lg font-black text-white">{stage.title}</h3>
                  <div className="space-y-3">
                    {stage.matches.map((match, index) => (
                      <PlayoffCard key={`${stage.title}-${match.source_match_id || match.id || index}`} match={match} />
                    ))}
                  </div>
                </section>
              ))}
            </div>
          ) : (
            <div className="w-full min-w-0 overflow-hidden rounded-2xl border border-dashed border-white/15 bg-black/20 p-4 sm:p-6">
              <h3 className="text-lg font-black text-white">Сетка плей-офф пока формируется</h3>
              <p className="mt-2 max-w-3xl text-sm leading-6 text-slate-400">
                Как только в базе появятся матчи плей-офф ЧМ-2026, этот блок автоматически покажет пары,
                даты, статус матчей, счёт и победителей. Дополнительная ручная правка страницы не потребуется.
              </p>

              <div className="mt-5 grid min-w-0 grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {['1/16 финала', '1/8 финала', '1/4 финала', '1/2 финала', 'Матч за 3-е место', 'Финал'].map((stage) => (
                  <div key={stage} className="w-full min-w-0 overflow-hidden rounded-2xl border border-white/10 bg-white/[0.035] p-4">
                    <div className="text-sm font-black text-white">{stage}</div>
                    <div className="mt-2 text-xs text-slate-500">Ожидаем данные матчей</div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}
