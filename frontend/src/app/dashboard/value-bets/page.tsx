'use client';
import { useEffect, useState, useMemo } from 'react';
import { api } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import {
  ShieldAlert,
  BrainCircuit,
  Lock,
  Clock,
  Trophy,
  Target,
  TrendingUp,
  LineChart,
  CalendarClock,
  Database,
  RefreshCw,
  Shield,
  BarChart3,
} from 'lucide-react';
import Link from 'next/link';
import { PageHeader } from '@/components/ui/page-header';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';

const proFeatureMatrix = [
  {
    icon: <BrainCircuit size={16} className="text-blue-400" />,
    title: 'AI risk manager',
    description: 'Анализ матча, confidence и новостного контекста.',
  },
  {
    icon: <Target size={16} className="text-emerald-400" />,
    title: 'CLV tracker',
    description: 'Аудит качества входа и контроль перевеса против closing line.',
  },
  {
    icon: <TrendingUp size={16} className="text-cyan-400" />,
    title: 'Backtest engine',
    description: 'Проверка стратегии на исторической выборке с ROI и drawdown.',
  },
  {
    icon: <LineChart size={16} className="text-violet-400" />,
    title: 'Full match analytics',
    description: 'Полный матч-разбор: вероятности, divergence, edge и xG.',
  },
  {
    icon: <CalendarClock size={16} className="text-blue-300" />,
    title: 'Upcoming match deep context',
    description: 'Глубокий AI-контекст по будущим матчам до начала линии.',
  },
];

const leagueOptions = [
  { value: 'ALL', label: 'Все лиги' },
  { value: 'PL', label: 'Premier League' },
  { value: 'PD', label: 'La Liga' },
  { value: 'SA', label: 'Serie A' },
  { value: 'BL1', label: 'Bundesliga' },
  { value: 'FL1', label: 'Ligue 1' },
  { value: 'CL', label: 'Champions League' },
  { value: 'ELC', label: 'Championship' },
  { value: 'DED', label: 'Eredivisie' },
  { value: 'BSA', label: 'Brasileirão' },
  { value: 'PPL', label: 'Primeira Liga' },
  { value: 'WC', label: 'World Cup' },
  { value: 'EC', label: 'Euro Championship' },
];
function getFallbackBetMeta(betType: string) {
  const normalized = String(betType || '').trim().toUpperCase();

  if (normalized.startsWith('ТБ ')) {
    return {
      marketType: 'Тотал',
      selectionName: betType.replace('ТБ ', 'Б '),
      isTotal: true,
    };
  }

  if (normalized.startsWith('ТМ ')) {
    return {
      marketType: 'Тотал',
      selectionName: betType.replace('ТМ ', 'М '),
      isTotal: true,
    };
  }

  return {
    marketType: 'Исход',
    selectionName: betType,
    isTotal: false,
  };
}

export default function ValueBetsPage() {
  const { subscription } = useAuth();
  const [bets, setBets] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [daysAhead, setDaysAhead] = useState(3);
  const [minEdge, setMinEdge] = useState(2.0);
  const [league, setLeague] = useState('ALL');
  const [analyzingIds, setAnalyzingIds] = useState<Record<string, boolean>>({});
  const [analysisResults, setAnalysisResults] = useState<Record<string, any>>({});

  const fetchBets = async () => {
    setLoading(true);
    setError('');
    try {
      const leagueFilter = league === 'ALL' ? undefined : league;
      const data = await api.getValueBets(daysAhead, minEdge, leagueFilter);
      setBets(data);
    } catch (err: any) {
      setError(err.message || 'Ошибка загрузки данных.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBets();
  }, [daysAhead, minEdge, league]);

  const groupedBets = useMemo(() => {
    const map = new Map();
    bets.forEach((bet) => {
      if (!map.has(bet.match_id)) {
        map.set(bet.match_id, {
          match_id: bet.match_id,
          match_name: bet.match_name,
          league_name: bet.league_name,
          match_date: bet.match_date,
          bets: [],
        });
      }
      map.get(bet.match_id).bets.push(bet);
    });
    return Array.from(map.values());
  }, [bets]);

  const handleAnalyze = async (match_id: number, bet_type: string) => {
    const key = `${match_id}_${bet_type}`;
    setAnalyzingIds((prev) => ({ ...prev, [key]: true }));

    try {
      const res = await api.analyzeBet(match_id, bet_type);
      setAnalysisResults((prev) => ({ ...prev, [key]: res }));
    } catch (err: any) {
      alert(err.message || 'Ошибка анализа');
    } finally {
      setAnalyzingIds((prev) => ({ ...prev, [key]: false }));
    }
  };

  const getDecisionClass = (action: string) => {
    if (action === 'ALLOW') return 'bg-emerald-950/40 border-emerald-500/40';
    if (action === 'REDUCE') return 'bg-yellow-950/40 border-yellow-500/40';
    return 'bg-red-950/40 border-red-500/40';
  };

  const getDecisionTextClass = (action: string) => {
    if (action === 'ALLOW') return 'text-emerald-400 drop-shadow-[0_0_10px_rgba(52,211,153,0.5)]';
    if (action === 'REDUCE') return 'text-yellow-400 drop-shadow-[0_0_10px_rgba(250,204,21,0.5)]';
    return 'text-red-400 drop-shadow-[0_0_10px_rgba(248,113,113,0.5)]';
  };

  const getPlacementBadgeClass = (status?: string) => {
    if (status === 'placed') return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
    if (status === 'skipped') return 'bg-red-500/10 text-red-400 border-red-500/20';
    return 'bg-white/[0.05] text-slate-400 border-white/[0.08]';
  };

  const getPlacementLabel = (status?: string) => {
    if (status === 'placed') return 'PLACED';
    if (status === 'skipped') return 'SKIPPED';
    return String(status || 'UNKNOWN').toUpperCase();
  };

  const getCacheStatusClass = (status?: string) => {
    if (status === 'fresh') return 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10';
    if (status === 'cached') return 'text-blue-400 border-blue-500/20 bg-blue-500/10';
    if (status === 'error') return 'text-red-400 border-red-500/20 bg-red-500/10';
    return 'text-slate-400 border-white/[0.08] bg-white/[0.04]';
  };

  const getConfidenceClass = (score?: number) => {
    const value = Number(score ?? 0);
    if (value >= 0.65) return 'text-emerald-400 border-emerald-500/20 bg-emerald-500/10';
    if (value >= 0.45) return 'text-yellow-400 border-yellow-500/20 bg-yellow-500/10';
    return 'text-red-400 border-red-500/20 bg-red-500/10';
  };

  const getBetTypeBadge = (betType: string) => {
    const normalized = String(betType || '').toUpperCase();

    if (normalized === 'П1' || normalized === 'X' || normalized === 'П2') {
      return {
        icon: <Target size={12} />,
        className: 'bg-white/[0.05] border-white/[0.08] text-white',
        group: '1X2',
      };
    }

    if (normalized === '1X' || normalized === 'X2' || normalized === '12') {
      return {
        icon: <Shield size={12} />,
        className: 'bg-blue-500/10 border-blue-500/20 text-blue-400',
        group: 'DOUBLE CHANCE',
      };
    }

    if (normalized.includes('ТБ') || normalized.includes('ТМ')) {
      return {
        icon: <BarChart3 size={12} />,
        className: 'bg-orange-500/10 border-orange-500/20 text-orange-400',
        group: 'TOTALS',
      };
    }

    return {
      icon: <Target size={12} />,
      className: 'bg-white/[0.05] border-white/[0.08] text-white',
      group: 'MARKET',
    };
  };

  return (
    <div className="max-w-7xl mx-auto space-y-8 md:space-y-10 relative">
      <div className="absolute top-0 right-0 w-[300px] md:w-[500px] h-[300px] md:h-[500px] bg-emerald-600/5 blur-[100px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

      <PageHeader
        title="Рыночные неэффективности"
        description="Активные ордера с подтвержденным математическим перевесом."
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:flex xl:flex-wrap glass rounded-2xl p-2 md:p-2.5 gap-2 md:gap-3 items-stretch shadow-lg border-white/[0.05] w-full xl:w-auto">
          <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 md:py-1.5 border border-white/[0.05] min-w-0">
            <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest shrink-0">Лига</span>
            <select
              value={league}
              onChange={(e) => setLeague(e.target.value)}
              className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right min-w-0 max-w-[180px] truncate"
            >
              {leagueOptions.map((option) => (
                <option key={option.value} value={option.value} className="bg-slate-900">
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 md:py-1.5 border border-white/[0.05] min-w-0">
            <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest shrink-0">Дни</span>
            <select
              value={daysAhead}
              onChange={(e) => setDaysAhead(Number(e.target.value))}
              className="bg-transparent text-white text-xs md:text-sm font-bold outline-none cursor-pointer appearance-none text-right min-w-0 max-w-[90px] truncate"
            >
              <option value={1} className="bg-slate-900">
                1д
              </option>
              <option value={3} className="bg-slate-900">
                3д
              </option>
              <option value={7} className="bg-slate-900">
                7д
              </option>
              <option value={14} className="bg-slate-900">
                14д
              </option>
            </select>
          </div>

          <div className="flex items-center justify-between gap-3 bg-[#030712] rounded-xl px-3 py-2 md:py-1.5 border border-white/[0.05] min-w-0 sm:col-span-2 xl:col-span-1">
            <span className="text-[10px] text-slate-500 font-bold uppercase tracking-widest shrink-0">Edge</span>
            <select
              value={minEdge}
              onChange={(e) => setMinEdge(Number(e.target.value))}
              className="bg-transparent text-emerald-400 text-xs md:text-sm font-black outline-none cursor-pointer appearance-none text-right min-w-0 max-w-[90px] truncate"
            >
              <option value={1.0} className="bg-slate-900">
                1%
              </option>
              <option value={2.0} className="bg-slate-900">
                2%
              </option>
              <option value={4.0} className="bg-slate-900">
                4%
              </option>
              <option value={8.0} className="bg-slate-900">
                8%
              </option>
            </select>
          </div>
        </div>
      </PageHeader>

      {!subscription?.can_use_pro_features && (
        <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-8 border border-blue-500/20">
          <div className="flex items-center gap-2 mb-5 md:mb-6">
            <Target size={16} className="text-blue-400 shrink-0" />
            <h2 className="text-lg md:text-2xl font-black text-white tracking-tight uppercase break-words">
              Pro feature matrix
            </h2>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4 md:gap-5">
            {proFeatureMatrix.map((feature) => (
              <div key={feature.title} className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4 md:p-5">
                <div className="flex items-center gap-2 mb-2 min-w-0">
                  {feature.icon}
                  <h3 className="text-sm md:text-base font-black text-white tracking-tight break-words min-w-0">
                    {feature.title}
                  </h3>
                </div>
                <p className="text-xs md:text-sm text-slate-400 font-light leading-relaxed break-words">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      )}

      {error && <ErrorState message={error} />}

      {loading ? (
        <LoadingSkeleton variant="card" count={3} />
      ) : groupedBets.length === 0 ? (
        <EmptyState
          icon={<ShieldAlert />}
          title="Ожидание новых данных"
          description="В данный момент система не фиксирует значимых отклонений в линии. Фоновый сканнер активен."
        />
      ) : (
        <div className="space-y-6 md:space-y-8 relative z-10">
          {groupedBets.map((matchGroup) => (
            <div
              key={matchGroup.match_id}
              className="glass rounded-[1.5rem] md:rounded-[2rem] p-1.5 md:p-2 overflow-hidden glow-border group min-w-0"
            >
              <div className="bg-[#030712] rounded-[1.25rem] md:rounded-[1.75rem] p-4 sm:p-5 md:p-8 flex flex-col border border-white/[0.02] min-w-0">
                <div className="flex flex-wrap items-center gap-2 md:gap-3 mb-4 md:mb-6 min-w-0">
                  <span className="text-[8px] md:text-[10px] font-black uppercase tracking-widest bg-white/[0.05] border border-white/[0.05] px-2 py-1 md:px-3 md:py-1.5 rounded-lg text-slate-400">
                    ID: {matchGroup.match_id}
                  </span>

                  {matchGroup.league_name && (
                    <span className="text-[8px] md:text-[10px] font-black uppercase tracking-widest bg-blue-500/10 border border-blue-500/20 px-2 py-1 md:px-3 md:py-1.5 rounded-lg text-blue-400 flex items-center gap-1.5 max-w-full">
                      <Trophy size={10} className="md:w-[12px] md:h-[12px] shrink-0" />
                      <span className="truncate">{matchGroup.league_name}</span>
                    </span>
                  )}

                  {matchGroup.match_date && (
                    <span className="text-[8px] md:text-[10px] font-bold uppercase tracking-widest text-slate-500 flex items-center gap-1.5 px-1 md:px-2 break-all">
                      <Clock size={10} className="md:w-[12px] md:h-[12px] shrink-0" />
                      {new Date(matchGroup.match_date).toLocaleString()}
                    </span>
                  )}
                </div>

                <h3 className="text-xl sm:text-2xl md:text-4xl font-black mb-6 md:mb-8 tracking-tighter text-white break-words">
                  {matchGroup.match_name}
                </h3>

                <div className="space-y-6 md:space-y-8 min-w-0">
                  {matchGroup.bets.map((bet: any) => {
                    const key = `${bet.match_id}_${bet.bet_type}`;
                    const isAnalyzing = analyzingIds[key];
                    const analysis = analysisResults[key];
                    const hasPro = subscription?.can_use_pro_features;
                    const betBadge = getBetTypeBadge(bet.bet_type);
                    const fallbackMeta = getFallbackBetMeta(bet.bet_type);
                    const marketType = bet.market_type || fallbackMeta.marketType;
                    const selectionName = bet.selection_name || fallbackMeta.selectionName;

                    return (
                      <div
                        key={bet.bet_type}
                        className="flex flex-col 2xl:flex-row justify-between gap-6 md:gap-8 border-t border-white/[0.05] pt-6 md:pt-8 first:border-0 first:pt-0 min-w-0"
                      >
                        <div className="flex-1 w-full flex flex-col justify-center min-w-0">
                          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-3 md:gap-4 text-sm">
                            <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
                              <div className="text-[10px] text-slate-500 mb-1.5 md:mb-2 font-bold uppercase tracking-widest break-words">
                                {marketType}
                              </div>
                              <div
                                className={`font-black text-lg sm:text-xl md:text-2xl inline-flex items-center gap-2 px-2 md:px-3 py-0.5 md:py-1 rounded-lg border max-w-full ${betBadge.className}`}
                              >
                                {betBadge.icon}
                                <span className="break-words">{selectionName}</span>
                              </div>
                            </div>

                            <div className="bg-white/[0.02] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
                              <div className="text-[10px] text-slate-500 mb-1.5 md:mb-2 font-bold uppercase tracking-widest">
                                Кэф рынка
                              </div>
                              <div className="font-mono font-black text-white text-xl md:text-2xl break-words">
                                {bet.available_odd.toFixed(2)}
                              </div>
                            </div>

                            <div className="bg-emerald-500/10 p-4 md:p-5 rounded-xl md:rounded-2xl border border-emerald-500/20 shadow-[0_0_20px_rgba(52,211,153,0.05)] relative overflow-hidden min-w-0 sm:col-span-2 xl:col-span-1">
                              <div className="absolute -right-4 -bottom-4 opacity-10">
                                <ShieldAlert size={60} className="md:w-[80px] md:h-[80px]" />
                              </div>
                              <div className="text-[10px] text-emerald-500 mb-1.5 md:mb-2 font-bold uppercase tracking-widest relative z-10">
                                Перевес
                              </div>
                              <div className="font-black text-emerald-400 text-2xl md:text-3xl tracking-tighter drop-shadow-[0_0_8px_rgba(52,211,153,0.4)] relative z-10 break-words">
                                +{(bet.edge * 100).toFixed(1)}%
                              </div>
                            </div>
                          </div>
                        </div>

                        <div className="w-full 2xl:w-[560px] flex flex-col justify-center 2xl:border-l border-white/[0.05] pt-6 2xl:pt-0 2xl:pl-8 min-w-0">
                          {!analysis ? (
                            <div className="h-full flex flex-col justify-center min-h-[160px] md:min-h-[220px]">
                              {!hasPro ? (
                                <div className="bg-[#0a0f1a] border border-blue-500/20 p-6 md:p-8 rounded-2xl md:rounded-3xl text-center shadow-2xl relative overflow-hidden h-full flex flex-col justify-center group/lock min-w-0">
                                  <div className="absolute -top-10 -right-10 text-blue-500/5 transition-transform duration-500 group-hover/lock:scale-110">
                                    <Lock size={120} className="md:w-[150px] md:h-[150px]" />
                                  </div>
                                  <div className="bg-blue-500/10 w-12 h-12 md:w-16 md:h-16 rounded-full flex items-center justify-center mx-auto mb-4 md:mb-5 border border-blue-500/30 relative z-10">
                                    <Lock className="text-blue-400" size={20} />
                                  </div>
                                  <h4 className="font-black text-lg md:text-xl text-white mb-2 md:mb-3 relative z-10 tracking-tight break-words">
                                    Pro feature matrix
                                  </h4>
                                  <p className="text-xs md:text-sm text-slate-400 mb-5 md:mb-6 relative z-10 leading-relaxed font-light break-words">
                                    Разблокируйте доступ к AI risk manager, CLV tracker, backtest engine, full match analytics и upcoming match deep context.
                                  </p>
                                  <Link
                                    href="/dashboard/subscription"
                                    className="bg-white text-slate-950 font-black py-3 px-6 rounded-xl transition-all hover:bg-slate-200 text-sm relative z-10 shadow-[0_0_20px_rgba(255,255,255,0.15)] hover:scale-105 inline-block"
                                  >
                                    Разблокировать
                                  </Link>
                                </div>
                              ) : (
                                <button
                                  onClick={() => handleAnalyze(bet.match_id, bet.bet_type)}
                                  disabled={isAnalyzing}
                                  className="w-full h-full min-h-[160px] md:min-h-[220px] bg-[#0a0f1a] border border-blue-500/30 hover:bg-blue-900/20 hover:border-blue-500/50 shadow-[0_0_30px_rgba(59,130,246,0.15)] text-white rounded-2xl md:rounded-3xl transition-all flex flex-col items-center justify-center gap-3 md:gap-4 disabled:opacity-70 group/btn relative overflow-hidden text-center p-4"
                                >
                                  <div className="absolute inset-0 bg-noise opacity-20"></div>
                                  <div
                                    className={`relative z-10 bg-blue-500/20 p-3 md:p-4 rounded-full border border-blue-500/30 ${
                                      isAnalyzing ? 'animate-pulse' : 'group-hover/btn:scale-110 transition-transform duration-500'
                                    }`}
                                  >
                                    <BrainCircuit size={24} className="md:w-[32px] md:h-[32px] text-blue-400" />
                                  </div>
                                  <span className="relative z-10 font-black text-lg md:text-xl tracking-tight break-words">
                                    {isAnalyzing ? 'Анализ нейросети...' : 'Запросить AI-Сводку'}
                                  </span>
                                  {!isAnalyzing && (
                                    <span className="relative z-10 text-[10px] md:text-xs font-bold uppercase tracking-widest text-blue-400 break-words">
                                      Контекст + Odds + Edge + Probabilities
                                    </span>
                                  )}
                                </button>
                              )}
                            </div>
                          ) : (
                            <div
                              className={`p-4 sm:p-5 md:p-8 rounded-2xl md:rounded-3xl border backdrop-blur-md shadow-2xl h-full flex flex-col justify-center relative overflow-hidden min-w-0 ${getDecisionClass(
                                analysis.decision.action
                              )}`}
                            >
                              <div
                                className={`absolute -right-6 -bottom-6 md:-right-10 md:-bottom-10 opacity-10 ${
                                  analysis.decision.action === 'ALLOW'
                                    ? 'text-emerald-500'
                                    : analysis.decision.action === 'REDUCE'
                                      ? 'text-yellow-500'
                                      : 'text-red-500'
                                }`}
                              >
                                <BrainCircuit size={100} className="md:w-[150px] md:h-[150px]" />
                              </div>

                              <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 mb-3 relative z-10 min-w-0">
                                <div className="text-[10px] font-bold uppercase tracking-widest text-slate-400 break-words">
                                  Вердикт системы
                                </div>
                                <div
                                  className={`px-2.5 py-1 rounded-md border text-[10px] font-black uppercase tracking-widest inline-flex items-center gap-1.5 w-fit ${getCacheStatusClass(
                                    analysis.cache_status
                                  )}`}
                                >
                                  {analysis.cache_status === 'cached' ? (
                                    <Database size={11} className="shrink-0" />
                                  ) : (
                                    <RefreshCw size={11} className="shrink-0" />
                                  )}
                                  <span className="break-words">
                                    {analysis.cache_status === 'cached'
                                      ? 'Use cached'
                                      : analysis.cache_status === 'fresh'
                                        ? 'Refresh forced'
                                        : analysis.cache_status || 'Unknown'}
                                  </span>
                                </div>
                              </div>

                              <div className="flex flex-col sm:flex-row sm:justify-between sm:items-end gap-4 mb-4 md:mb-6 relative z-10 min-w-0">
                                <span
                                  className={`font-black text-2xl sm:text-3xl md:text-4xl tracking-tighter break-words ${getDecisionTextClass(
                                    analysis.decision.action
                                  )}`}
                                >
                                  {analysis.decision.action}
                                </span>
                                <div className="text-left sm:text-right min-w-0">
                                  <div className="text-[10px] font-bold uppercase tracking-widest text-slate-500 mb-1 break-words">
                                    Реком. Сайз
                                  </div>
                                  <span className="font-black text-white text-xl md:text-2xl tracking-tighter break-words">
                                    {(analysis.decision.final_stake_pct * 100).toFixed(2)}%
                                  </span>
                                </div>
                              </div>

                              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4 md:mb-6 relative z-10">
                                <div className={`border p-3 rounded-xl min-w-0 ${getConfidenceClass(analysis.confidence_score)}`}>
                                  <div className="text-[9px] uppercase tracking-widest font-bold mb-1 flex items-center gap-1 break-words">
                                    <BrainCircuit size={11} className="shrink-0" /> Confidence
                                  </div>
                                  <div className="text-lg font-black break-words">
                                    {(Number(analysis.confidence_score ?? 0) * 100).toFixed(0)}%
                                  </div>
                                </div>

                                <div className={`border p-3 rounded-xl min-w-0 ${getPlacementBadgeClass(analysis.status)}`}>
                                  <div className="text-[9px] uppercase tracking-widest font-bold mb-1 break-words">
                                    Placement
                                  </div>
                                  <div className="text-sm font-black uppercase mt-1 break-words">
                                    {getPlacementLabel(analysis.status)}
                                  </div>
                                </div>
                              </div>

                              <div className="text-sm md:text-base text-slate-300 mb-4 md:mb-6 leading-[1.8] font-light relative z-10 bg-[#0a0f1a]/80 p-4 md:p-5 rounded-xl border-l-4 border-blue-500/50 shadow-inner break-words">
                                <div className="text-[10px] font-bold uppercase tracking-widest text-blue-400/70 mb-2 flex items-center gap-2 break-words">
                                  <BrainCircuit size={12} className="shrink-0" /> Аналитическая сводка
                                </div>
                                {analysis.detailed_reason || analysis.llm_reason}
                              </div>

                              <div className="flex flex-col sm:flex-row sm:justify-between sm:items-center gap-2 text-[10px] font-bold uppercase tracking-widest mt-auto pt-4 md:pt-5 border-t border-white/[0.05] relative z-10 min-w-0">
                                <span className="text-slate-500 break-words">
                                  Статус: <span className="text-white ml-1 text-xs md:text-sm break-words">{analysis.status}</span>
                                </span>
                                {analysis.already_settled && (
                                  <span className="text-yellow-500 bg-yellow-500/10 px-2 py-1 rounded w-fit">
                                    Запись в логах
                                  </span>
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}