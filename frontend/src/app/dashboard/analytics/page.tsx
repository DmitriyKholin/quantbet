'use client';

function normalizeAiSummaryResponse(data: any) {
  const nested = data?.ai || data?.summary || data?.result || {};

  const detailedReason =
    data?.detailed_reason ||
    data?.detailedReason ||
    data?.reason ||
    data?.analysis ||
    data?.text ||
    nested?.detailed_reason ||
    nested?.detailedReason ||
    nested?.reason ||
    nested?.analysis ||
    nested?.text ||
    '';

  return {
    ...data,
    detailed_reason:
      typeof detailedReason === 'string' && detailedReason.trim().length > 0
        ? detailedReason.trim()
        : 'AI: Не удалось получить сводку в данный момент.',
    confidence:
      data?.confidence ??
      nested?.confidence ??
      null,
    recommendation:
      data?.recommendation ??
      nested?.recommendation ??
      data?.action ??
      nested?.action ??
      null,
    cache_status:
      data?.cache_status ??
      data?.cacheStatus ??
      nested?.cache_status ??
      nested?.cacheStatus ??
      null,
  };
}


import { useEffect, useMemo, useState } from 'react';
import { createPortal } from 'react-dom';
import { api } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import {
  Activity,
  ChevronDown,
  ChevronUp,
  BrainCircuit,
  CalendarClock,
  Shield,
  AlertTriangle,
  Gauge,
  Info,
  GitMerge,
  Scale,
  Sigma,
  RefreshCw,
  Database,
  Trophy,
  Filter,
  HelpCircle,
  X,
} from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { PaywallCard } from '@/components/ui/paywall-card';
import { ErrorState } from '@/components/ui/error-state';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';

type AiSummaryState = {
  uncertainty_score: number;
  injuries_risk: string;
  detailed_reason: string;
  confidence_score: number;
  cache_status?: string;
};

const TERMS = {
  'Blend Weights':
    'Доли алгоритмов (ML CatBoost и Poisson xG) в итоговом расчете вероятностей. Баланс зависит от специфики и предсказуемости лиги.',
  'Рынок vs итоговая вероятность':
    'Разница между итоговой откалиброванной вероятностью сервиса и скрытой (implied) вероятностью букмекера (в п.п.).',
  'Value по итоговой вероятности':
    'Математический перевес (+EV) по конкретным исходам. Рассчитывается на базе итоговой откалиброванной вероятности сервиса и коэффициентов рынка.',
  Confidence:
    'Уверенность AI в корректности контекстной сводки. Чем выше, тем надежнее интерпретация новостей и состава.',
  Uncertainty:
    'Индекс хаоса матча. Чем выше, тем выше нестабильность и риск снижения сайза либо блокировки входа.',
  'Injuries Risk':
    'Оценка влияния травм, дисквалификаций и кадровых потерь на надежность модели перед матчем.',
  'AI Cache Status':
    'Use cached — взять готовую AI-сводку из кэша. Refresh forced — принудительно заново запросить AI и обновить explanation.',
};

export default function AnalyticsPage() {
  const { subscription } = useAuth();
  const [upcoming, setUpcoming] = useState<any>(null);
  const [daysAhead, setDaysAhead] = useState(3);
  const [selectedLeague, setSelectedLeague] = useState('ALL');
  const [loadingUpcoming, setLoadingUpcoming] = useState(true);
  const [errorUpcoming, setErrorUpcoming] = useState('');
  const [expandedMatches, setExpandedMatches] = useState<Record<number, boolean>>({});
  const [aiLoading, setAiLoading] = useState<Record<number, boolean>>({});
  const [aiSummaries, setAiSummaries] = useState<Record<number, AiSummaryState>>({});
  const [activeTerm, setActiveTerm] = useState<{ title: string; desc: string; x: number; y: number } | null>(null);

  const isPro = subscription?.can_use_pro_features;

  useEffect(() => {
    if (!isPro) {
      setLoadingUpcoming(false);
      return;
    }

    const fetchUpcoming = async () => {
      setLoadingUpcoming(true);
      setErrorUpcoming('');
      try {
        const upcomingRes = await api.getUpcomingAnalytics(days_ahead_sanitized(daysAhead));
        setUpcoming(upcomingRes);
      } catch (err: any) {
        setErrorUpcoming(err.message || 'Не удалось загрузить будущую аналитику.');
      } finally {
        setLoadingUpcoming(false);
      }
    };

    fetchUpcoming();
  }, [isPro, daysAhead]);

  const handleLoadAiSummary = async (matchId: number, refreshForced: boolean = false) => {
    setAiLoading((prev) => ({ ...prev, [matchId]: true }));
    try {
      const raw = await api.getMatchAiSummary(matchId);
      const res = normalizeAiSummaryResponse(raw);
      setAiSummaries((prev) => ({
        ...prev,
        [matchId]: {
          uncertainty_score: res.uncertainty_score,
          injuries_risk: res.injuries_risk,
          detailed_reason: res.detailed_reason,
          confidence_score: res.confidence_score,
          cache_status: res.cache_status || (refreshForced ? 'fresh' : 'cached'),
        },
      }));
    } catch (err: any) {
      console.error('AI summary load failed', err);
      setAiSummaries((prev) => ({
        ...prev,
        [matchId]: {
          uncertainty_score: 0.5,
          injuries_risk: 'unknown',
          detailed_reason: 'AI: Не удалось получить сводку в данный момент.',
          confidence_score: 0.0,
          cache_status: 'error',
        },
      }));
    } finally {
      setAiLoading((prev) => ({ ...prev, [matchId]: false }));
    }
  };

  const toggleExpand = (id: number) => {
    setExpandedMatches((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const getInjuriesRiskClass = (risk?: string) => {
    const value = String(risk || '').toLowerCase();
    if (value === 'high') return 'text-red-400 border-red-500/20 bg-red-500/10';
    if (value === 'medium') return 'text-yellow-400 border-yellow-500/20 bg-yellow-500/10';
    if (value === 'low') return 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10';
    return 'text-slate-400 border-white/[0.08] bg-white/[0.04]';
  };

  const getConfidenceClass = (score?: number) => {
    const value = Number(score ?? 0);
    if (value >= 0.65) return 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10';
    return 'text-red-400 border-red-500/20 bg-red-500/10';
  };

  const getDivergenceClass = (value?: number) => {
    const absValue = Math.abs(Number(value ?? 0));
    if (absValue >= 5) return 'text-emerald-400';
    if (absValue >= 2) return 'text-yellow-400';
    return 'text-slate-300';
  };

  const getEdgeClass = (value?: number | null) => {
    const num = Number(value ?? 0);
    if (num > 0) return 'text-emerald-400';
    if (num < 0) return 'text-red-400';
    return 'text-slate-400';
  };

  const getCacheStatusClass = (status?: string) => {
    if (status === 'fresh') return 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10';
    if (status === 'cached') return 'text-blue-400 border-blue-500/20 bg-blue-500/10';
    if (status === 'error') return 'text-red-400 border-red-500/20 bg-red-500/10';
    return 'text-slate-400 border-white/[0.08] bg-white/[0.04]';
  };

  const allUpcomingMatches = useMemo(() => {
    return Array.isArray(upcoming?.matches) ? upcoming.matches : [];
  }, [upcoming]);

  const leagueOptions = useMemo(() => {
    const leagueNames = allUpcomingMatches              
      .map((m: any) => String(m.league_name || '').trim())
      .filter((x: string) => x.length > 0) as string[];
     const unique = Array.from(new Set<string>(leagueNames)).sort((a, b) =>
       a.localeCompare(b, 'ru')
     );

    return ['ALL', ...unique];
  }, [allUpcomingMatches]);

  useEffect(() => {
  console.log('UPCOMING MATCHES COUNT:', allUpcomingMatches.length);
  console.log('UPCOMING LEAGUES:', Array.from(new Set(allUpcomingMatches.map((m: any) => String(m.league_name || '' ).trim()).filter(Boolean))).sort());
}, [allUpcomingMatches]);

const filteredUpcomingMatches = useMemo(() => {
    if (selectedLeague === 'ALL') return allUpcomingMatches;
    return allUpcomingMatches.filter((m: any) => String(m.league_name || '') === selectedLeague);
  }, [allUpcomingMatches, selectedLeague]);

  function days_ahead_sanitized(value: number) {
    if (value < 1) return 1;
    if (value > 14) return 14;
    return value;
  }

  const TermHelper = ({
    termKey,
    label,
    icon,
  }: {
    termKey: keyof typeof TERMS;
    label: string;
    icon?: React.ReactNode;
  }) => (
    <div
      onClick={(e) => {
        e.stopPropagation();
        setActiveTerm({ title: label, desc: TERMS[termKey], x: e.clientX, y: e.clientY });
      }}
      className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-3 flex items-center gap-2 cursor-pointer hover:text-blue-400 transition-colors w-fit group break-words"
    >
      {icon} {label}{' '}
      <HelpCircle size={14} className="text-blue-500/50 group-hover:text-blue-400 transition-colors shrink-0" />
    </div>
  );

  let popupStyle: React.CSSProperties = {};
  if (activeTerm) {
    const vw = typeof document !== 'undefined' ? document.documentElement.clientWidth : 1000;
    const vh = typeof document !== 'undefined' ? document.documentElement.clientHeight : 1000;

    const PADDING = 16;
    const MOBILE_PADDING = 12;
    const MOBILE_BREAKPOINT = 640;
    const isMobileViewport = vw < MOBILE_BREAKPOINT;
    const POPUP_WIDTH = isMobileViewport ? Math.min(vw - MOBILE_PADDING * 2, 340) : 300;
    const ESTIMATED_HEIGHT = isMobileViewport ? 220 : 160;

    let x = activeTerm.x - POPUP_WIDTH / 2;
    let y = activeTerm.y + 20;

    if (!isMobileViewport) {
      if (activeTerm.x > vw * 0.6) {
        x = activeTerm.x - POPUP_WIDTH + 20;
      } else if (activeTerm.x < vw * 0.4) {
        x = activeTerm.x - 20;
      }
    }

    const horizontalPadding = isMobileViewport ? MOBILE_PADDING : PADDING;
    x = Math.max(horizontalPadding, Math.min(x, vw - POPUP_WIDTH - horizontalPadding));

    if (y + ESTIMATED_HEIGHT > vh - PADDING) {
      y = activeTerm.y - ESTIMATED_HEIGHT - 15;
    }

    y = Math.max(PADDING, y);

    popupStyle = { left: `${x}px`, top: `${y}px`, width: `${POPUP_WIDTH}px` };
  }

  if (!isPro) {
    return (
      <div className="max-w-6xl mx-auto space-y-6 md:space-y-8 relative min-h-[80vh] md:min-h-[90vh] flex flex-col">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 md:gap-6 opacity-20 blur-[10px] select-none pointer-events-none mt-2 md:mt-4 transform-gpu backface-hidden">
          <div className="h-32 md:h-40 bg-blue-900/50 rounded-2xl md:rounded-3xl border border-blue-500/20"></div>
          <div className="h-32 md:h-40 bg-emerald-900/50 rounded-2xl md:rounded-3xl border border-emerald-500/20"></div>
        </div>
        <div className="h-48 md:h-72 bg-slate-800 rounded-2xl md:rounded-3xl opacity-20 blur-[10px] select-none pointer-events-none mt-4 md:mt-6 flex-1 border border-white/[0.1] transform-gpu backface-hidden"></div>
        <PaywallCard
          variant="overlay"
          title="PRO Аналитика"
          description="AI risk manager, full match analytics и upcoming match deep context."
          priceRub={490}
        />
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-8 md:space-y-12">
      <PageHeader
        title="Пре-матч Аналитика (Dixon-Coles & ML)"
        description="Глубокий разбор предстоящих матчей."
      />

      <div className="flex flex-col gap-4 mb-6 md:mb-8">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 w-full xl:w-auto xl:flex xl:flex-wrap xl:items-center">
          <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05] min-w-0">
            <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest flex items-center gap-1 shrink-0">
              <CalendarClock size={12} /> Горизонт
            </span>
            <select
              value={daysAhead}
              onChange={(e) => setDaysAhead(Number(e.target.value))}
              className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right min-w-0 max-w-[140px] truncate"
            >
              <option value={1} className="bg-slate-900">
                24 Часа
              </option>
              <option value={3} className="bg-slate-900">
                3 Дня
              </option>
              <option value={7} className="bg-slate-900">
                7 Дней
              </option>
              <option value={14} className="bg-slate-900">
                14 Дней
              </option>
            </select>
          </div>

          <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 border border-white/[0.05] min-w-0">
            <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest flex items-center gap-1 shrink-0">
              <Filter size={12} /> Лига
            </span>
            <select
              value={selectedLeague}
              onChange={(e) => setSelectedLeague(e.target.value)}
              className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right min-w-0 max-w-[190px] truncate"
            >
              <option value="ALL" className="bg-slate-900">
                Все лиги
              </option>
              {leagueOptions
                .filter((option) => option !== 'ALL')
                .map((leagueName) => (
                  <option key={leagueName} value={leagueName} className="bg-slate-900">
                    {leagueName}
                  </option>
                ))}
            </select>
          </div>
        </div>
      </div>

      <div className="mb-6 rounded-xl border border-white/[0.05] bg-white/[0.02] px-4 py-3 text-xs md:text-sm text-slate-300 flex items-start gap-3">
        <Info size={16} className="shrink-0 mt-0.5 text-blue-400" />
        <div className="min-w-0">
          <span className="font-black text-white">Source note:</span> ML + Poisson + market blend.
          <span className="block text-slate-400 mt-1">
            Для получения расшифровки терминов нажимайте на иконку вопроса ❔ рядом с заголовками.
          </span>
        </div>
      </div>

      {loadingUpcoming ? (
        <LoadingSkeleton variant="card" count={3} />
      ) : errorUpcoming ? (
        <ErrorState message={errorUpcoming} />
      ) : filteredUpcomingMatches.length === 0 ? (
        <div className="glass p-10 md:p-16 text-center rounded-[2rem] border-dashed border-white/[0.1] text-slate-400 font-light">
          Матчей не найдено{selectedLeague !== 'ALL' ? ` для лиги "${selectedLeague}"` : ''} на ближайшие {daysAhead} дн.
        </div>
      ) : (
        <div className="space-y-4 md:space-y-6">
          {filteredUpcomingMatches.map((m: any) => {
            const isExpanded = expandedMatches[m.match_id];
            const loadingAi = aiLoading[m.match_id];
            const aiData = aiSummaries[m.match_id];

            return (
              <div
                key={m.match_id}
                className="glass rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] overflow-hidden transition-all duration-300 hover:border-blue-500/30"
              >
                <div
                  className="p-4 sm:p-5 md:p-6 flex flex-col sm:flex-row justify-between sm:items-center gap-4 cursor-pointer select-none min-w-0"
                  onClick={() => toggleExpand(m.match_id)}
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 sm:gap-3 mb-2 flex-wrap min-w-0">
                      <span className="text-[10px] font-bold uppercase tracking-widest text-blue-400 bg-blue-500/10 px-2 py-1 rounded inline-flex items-center gap-1.5 max-w-full">
                        <Trophy size={11} className="shrink-0" />
                        <span className="truncate">{m.league_name || 'ТУРНИР'}</span>
                      </span>
                      <span className="text-[10px] font-mono text-slate-500 break-all">
                        {new Date(m.match_date).toLocaleString()}
                      </span>
                      {m.source_note && (
                        <span className="text-[10px] font-bold uppercase tracking-widest text-cyan-300 bg-cyan-500/10 px-2 py-1 rounded border border-cyan-500/20 max-w-full break-words">
                          {m.source_note}
                        </span>
                      )}
                    </div>
                    <h3 className="text-lg sm:text-xl md:text-2xl font-black text-white tracking-tight break-words">
                      {m.match_name}
                    </h3>
                  </div>

                  <div className="flex items-center gap-4 sm:gap-6 self-start sm:self-auto shrink-0">
                    <div className="bg-white/[0.05] p-2 rounded-full text-slate-400">
                      {isExpanded ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
                    </div>
                  </div>
                </div>

                {isExpanded && (
                  <div className="p-4 sm:p-5 md:p-6 border-t border-white/[0.05] bg-black/20 overflow-hidden">
                    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
                      <div className="bg-white/[0.02] p-4 rounded-xl border border-white/[0.05] min-w-0">
                        <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-2">
                          1X2 Финальные вероятности
                        </div>
                        <div className="grid grid-cols-3 gap-2 text-xs sm:text-sm font-black text-white">
                          <span className="break-words">П1: {m.prob_1.toFixed(1)}%</span>
                          <span className="text-slate-400 break-words">X: {m.prob_x.toFixed(1)}%</span>
                          <span className="break-words text-right sm:text-left">П2: {m.prob_2.toFixed(1)}%</span>
                        </div>
                      </div>

                      <div className="bg-white/[0.02] p-4 rounded-xl border border-white/[0.05] min-w-0">
                        <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-2 flex items-center gap-1">
                          <Shield size={12} className="shrink-0" /> Двойной шанс
                        </div>
                        <div className="grid grid-cols-3 gap-2 text-xs sm:text-sm font-black text-slate-300">
                          <span className="text-blue-300 break-words">1X: {(m.prob_1 + m.prob_x).toFixed(1)}%</span>
                          <span className="text-slate-300 break-words">12: {(m.prob_1 + m.prob_2).toFixed(1)}%</span>
                          <span className="text-red-300 break-words text-right sm:text-left">
                            X2: {(m.prob_x + m.prob_2).toFixed(1)}%
                          </span>
                        </div>
                      </div>

                      <div className="bg-white/[0.02] p-4 rounded-xl border border-white/[0.05] min-w-0">
                        <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-2">
                          Голы и Тоталы
                        </div>
                        <div className="grid grid-cols-1 gap-1.5 text-xs sm:text-sm font-black text-white">
                          <span className="text-emerald-400 break-words">ОЗ(Да): {m.btts_yes.toFixed(1)}%</span>
                          <span className="text-orange-400 break-words">ТБ 2.5: {m.over_25.toFixed(1)}%</span>
                          <span className="text-slate-400 break-words">ТМ 2.5: {(100 - m.over_25).toFixed(1)}%</span>
                        </div>
                      </div>

                      <div className="bg-white/[0.02] p-4 rounded-xl border border-white/[0.05] min-w-0">
                        <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-2">
                          Букмекер (Рынок)
                        </div>
                        {m.bk_odds && m.bk_odds.home_win ? (
                          <div className="grid grid-cols-3 gap-2 text-xs sm:text-sm font-mono text-slate-300">
                            <span className="break-words">П1: {m.bk_odds.home_win}</span>
                            <span className="text-slate-500 break-words">X: {m.bk_odds.draw}</span>
                            <span className="break-words text-right sm:text-left">П2: {m.bk_odds.away_win}</span>
                          </div>
                        ) : (
                          <div className="text-xs text-slate-500 font-light">Линия не вышла</div>
                        )}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 xl:grid-cols-3 gap-4 mb-6">
                      <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl border border-white/[0.05] min-w-0">
                        <TermHelper
                          termKey="Blend Weights"
                          label="Blend Weights"
                          icon={<GitMerge size={13} className="text-cyan-400 shrink-0" />}
                        />
                        {m.blend_weights ? (
                          <div className="space-y-2">
                            {Object.entries(m.blend_weights).map(([key, value]: [string, any]) => (
                              <div key={key} className="flex items-center justify-between gap-3 text-sm">
                                <span className="text-slate-400 font-bold uppercase tracking-widest break-words min-w-0">
                                  {key}
                                </span>
                                <span className="font-black text-white shrink-0">
                                  {(Number(value) * 100).toFixed(0)}%
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-slate-500 font-light">Нет данных blend weights</div>
                        )}
                      </div>

                      <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl border border-white/[0.05] min-w-0">
                        <TermHelper
                          termKey="Рынок vs итоговая вероятность"
                          label="Рынок vs итоговая вероятность"
                          icon={<Scale size={13} className="text-blue-400 shrink-0" />}
                        />
                        {m.market_vs_model_divergence ? (
                          <div className="space-y-2">
                            {Object.entries(m.market_vs_model_divergence).map(([outcome, value]: [string, any]) => (
                              <div key={outcome} className="flex items-center justify-between gap-3 text-sm">
                                <span className="text-slate-400 font-bold uppercase tracking-widest break-words min-w-0">
                                  {outcome}
                                </span>
                                <span className={`font-black shrink-0 ${getDivergenceClass(value)}`}>
                                  {Number(value) > 0 ? '+' : ''}
                                  {Number(value).toFixed(2)} п.п.
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-slate-500 font-light">Нет рыночной линии для расчета</div>
                        )}
                      </div>

                      <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl border border-white/[0.05] min-w-0">
                        <TermHelper
                          termKey="Value по итоговой вероятности"
                          label="Value по итоговой вероятности"
                          icon={<Sigma size={13} className="text-emerald-400 shrink-0" />}
                        />
                        {m.edge_by_outcome && m.edge_by_outcome.length > 0 ? (
                          <div className="space-y-2">
                            {m.edge_by_outcome.map((row: any) => (
                              <div key={row.outcome} className="flex items-center justify-between gap-3 text-sm">
                                <span className="text-slate-400 font-bold uppercase tracking-widest break-words min-w-0">
                                  {row.outcome}
                                </span>
                                <span className={`font-black shrink-0 ${getEdgeClass(row.edge_pct)}`}>
                                  {Number(row.edge_pct) > 0 ? '+' : ''}
                                  {Number(row.edge_pct).toFixed(2)}%
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-slate-500 font-light">Edge появится при наличии odds</div>
                        )}
                      </div>
                    </div>

                    <div className="grid grid-cols-1 xl:grid-cols-2 gap-4">
                      {m.top_scores && m.top_scores.length > 0 && (
                        <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl border border-white/[0.05] h-full min-w-0">
                          <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-3 flex flex-col xs:flex-row xs:items-center xs:justify-between gap-2">
                            <span className="flex items-center gap-2 min-w-0">
                              <Activity size={14} className="text-emerald-400 shrink-0" /> Вероятный счет
                            </span>
                            <span className="font-mono text-[9px] break-words">
                              xG: {m.home_xg.toFixed(2)} - {m.away_xg.toFixed(2)}
                            </span>
                          </div>

                          <div className="grid grid-cols-1 min-[420px]:grid-cols-3 gap-3">
                            {m.top_scores.map((ts: any, i: number) => (
                              <div
                                key={i}
                                className="bg-emerald-500/10 border border-emerald-500/20 rounded-lg p-3 text-center min-w-0"
                              >
                                <div className="text-lg font-black text-white break-words">{ts.score}</div>
                                <div className="text-[10px] font-mono text-emerald-400 mt-1">
                                  {ts.prob.toFixed(1)}%
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}

                      <div className="bg-blue-900/10 p-4 md:p-5 rounded-xl border border-blue-500/20 h-full min-w-0">
                        <div className="flex items-center justify-between gap-3 mb-3 flex-wrap">
                          <div
                            className="text-[10px] uppercase font-bold tracking-widest text-slate-500 flex items-center gap-2 cursor-pointer hover:text-blue-400 transition-colors w-fit group break-words"
                            onClick={(e) => {
                              e.stopPropagation();
                              setActiveTerm({
                                title: 'Статус кэша AI',
                                desc: TERMS['AI Cache Status'],
                                x: e.clientX,
                                y: e.clientY,
                              });
                            }}
                          >
                            <BrainCircuit size={14} className="text-blue-400 shrink-0" /> AI-Анализ Контекста{' '}
                            <HelpCircle
                              size={14}
                              className="text-blue-500/50 group-hover:text-blue-400 shrink-0"
                            />
                          </div>

                          {aiData && (
                            <div
                              className={`px-2.5 py-1 rounded-md border text-[10px] font-black uppercase tracking-widest inline-flex items-center gap-1.5 ${getCacheStatusClass(
                                aiData.cache_status
                              )}`}
                            >
                              {aiData.cache_status === 'cached' ? (
                                <Database size={11} className="shrink-0" />
                              ) : (
                                <RefreshCw size={11} className="shrink-0" />
                              )}
                              <span className="break-words">
                                {aiData.cache_status === 'cached'
                                  ? 'Use cached'
                                  : aiData.cache_status === 'fresh'
                                    ? 'Refresh forced'
                                    : 'Unknown'}
                              </span>
                            </div>
                          )}
                        </div>

                        {!aiData ? (
                          <div className="space-y-3 min-h-[220px] flex flex-col">
                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handleLoadAiSummary(m.match_id, false);
                              }}
                              disabled={loadingAi}
                              className="w-full flex-1 bg-[#0a0f1a] border border-blue-500/20 hover:border-blue-500/40 hover:bg-blue-950/20 rounded-xl transition-all flex flex-col items-center justify-center gap-3 text-white p-4 text-center"
                            >
                              {loadingAi ? (
                                <>
                                  <Activity className="animate-spin text-blue-400" size={22} />
                                  <span className="text-sm font-bold break-words">
                                    Анализируем новости и контекст...
                                  </span>
                                </>
                              ) : (
                                <>
                                  <Database className="text-blue-400" size={24} />
                                  <span className="text-sm font-bold break-words">Use cached AI</span>
                                  <span className="text-[10px] uppercase tracking-widest text-slate-500 break-words">
                                    refresh AI / use cached
                                  </span>
                                </>
                              )}
                            </button>

                            <button
                              onClick={(e) => {
                                e.stopPropagation();
                                handleLoadAiSummary(m.match_id, true);
                              }}
                              disabled={loadingAi}
                              className="w-full bg-blue-600/90 hover:bg-blue-500 disabled:opacity-50 text-white font-bold px-4 py-3 rounded-xl transition-all shadow-[0_0_20px_rgba(37,99,235,0.25)] text-sm flex items-center justify-center gap-2 text-center"
                            >
                              <RefreshCw size={16} className={loadingAi ? 'animate-spin shrink-0' : 'shrink-0'} />
                              <span className="break-words">refresh AI / refresh forced</span>
                            </button>
                          </div>
                        ) : (
                          <div className="space-y-4 flex flex-col min-w-0">
                            <div className="flex flex-col sm:flex-row flex-wrap gap-2">
                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleLoadAiSummary(m.match_id, false);
                                }}
                                disabled={loadingAi}
                                className="inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-blue-300 bg-white/[0.04] border border-white/[0.08] hover:bg-white/[0.08] disabled:opacity-50 transition-colors text-center"
                              >
                                <Database size={13} className="shrink-0" />
                                <span className="break-words">use cached</span>
                              </button>

                              <button
                                onClick={(e) => {
                                  e.stopPropagation();
                                  handleLoadAiSummary(m.match_id, true);
                                }}
                                disabled={loadingAi}
                                className="inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl text-xs font-bold text-white bg-blue-600 hover:bg-blue-500 disabled:opacity-50 transition-colors text-center"
                              >
                                <RefreshCw
                                  size={13}
                                  className={loadingAi ? 'animate-spin shrink-0' : 'shrink-0'}
                                />
                                <span className="break-words">refresh AI</span>
                              </button>
                            </div>

                            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                              <div className="bg-white/[0.03] border border-white/[0.05] rounded-xl p-3 min-w-0">
                                <div
                                  className="text-[9px] uppercase tracking-widest text-slate-500 font-bold mb-1 flex items-center gap-1 cursor-pointer hover:text-blue-400 transition-colors w-fit group break-words"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveTerm({
                                      title: 'Uncertainty',
                                      desc: TERMS['Uncertainty'],
                                      x: e.clientX,
                                      y: e.clientY,
                                    });
                                  }}
                                >
                                  <Gauge size={11} className="shrink-0" /> Uncertainty{' '}
                                  <HelpCircle
                                    size={11}
                                    className="text-blue-500/50 group-hover:text-blue-400 shrink-0"
                                  />
                                </div>
                                <div className="text-lg font-black text-white break-words">
                                  {Number(aiData.uncertainty_score ?? 0.5).toFixed(2)}
                                </div>
                              </div>

                              <div className={`border rounded-xl p-3 min-w-0 ${getInjuriesRiskClass(aiData.injuries_risk)}`}>
                                <div
                                  className="text-[9px] uppercase tracking-widest font-bold mb-1 flex items-center gap-1 cursor-pointer hover:text-blue-400 transition-colors w-fit group break-words"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveTerm({
                                      title: 'Injuries Risk',
                                      desc: TERMS['Injuries Risk'],
                                      x: e.clientX,
                                      y: e.clientY,
                                    });
                                  }}
                                >
                                  <AlertTriangle size={11} className="shrink-0" /> Injuries{' '}
                                  <HelpCircle
                                    size={11}
                                    className="text-blue-500/50 group-hover:text-blue-400 shrink-0"
                                  />
                                </div>
                                <div className="text-sm font-black uppercase mt-1 break-words">
                                  {aiData.injuries_risk}
                                </div>
                              </div>

                              <div className={`border rounded-xl p-3 min-w-0 ${getConfidenceClass(aiData.confidence_score)}`}>
                                <div
                                  className="text-[9px] uppercase tracking-widest font-bold mb-1 flex items-center gap-1 cursor-pointer hover:text-blue-400 transition-colors w-fit group break-words"
                                  onClick={(e) => {
                                    e.stopPropagation();
                                    setActiveTerm({
                                      title: 'Confidence',
                                      desc: TERMS['Confidence'],
                                      x: e.clientX,
                                      y: e.clientY,
                                    });
                                  }}
                                >
                                  <BrainCircuit size={11} className="shrink-0" /> Confidence{' '}
                                  <HelpCircle
                                    size={11}
                                    className="text-blue-500/50 group-hover:text-blue-400 shrink-0"
                                  />
                                </div>
                                <div className="text-lg font-black break-words">
                                  {(Number(aiData.confidence_score ?? 0) * 100).toFixed(0)}%
                                </div>
                              </div>
                            </div>

                            <div className="text-sm text-slate-300 font-light leading-relaxed border-l-2 border-blue-500/50 pl-4 py-2 mt-2 bg-white/[0.02] rounded-r-xl break-words">
                              {aiData.detailed_reason}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {activeTerm &&
        typeof document !== 'undefined' &&
        createPortal(
          <div className="fixed inset-0 z-[9999]" onClick={() => setActiveTerm(null)}>
            <div
              className="fixed glass border-blue-500/30 p-4 sm:p-5 rounded-2xl shadow-[0_10px_50px_rgba(0,0,0,0.8)] animate-in fade-in zoom-in-95 duration-200 bg-[#0a0f1a]/95 backdrop-blur-xl max-w-[calc(100vw-24px)]"
              style={popupStyle}
              onClick={(e) => e.stopPropagation()}
            >
              <div className="flex items-start justify-between gap-3 mb-3">
                <h3 className="text-sm font-black text-white flex items-start gap-2 min-w-0 break-words">
                  <Info size={16} className="text-blue-400 shrink-0 mt-0.5" />
                  <span className="break-words">{activeTerm.title}</span>
                </h3>
                <button
                  onClick={() => setActiveTerm(null)}
                  className="text-slate-500 hover:text-white transition-colors -mt-1 -mr-1 p-1 rounded-full hover:bg-white/[0.1] shrink-0"
                >
                  <X size={16} />
                </button>
              </div>
              <p className="text-slate-300 text-xs leading-relaxed font-light break-words">
                {activeTerm.desc}
              </p>
            </div>
          </div>,
          document.body
        )}
    </div>
  );
}