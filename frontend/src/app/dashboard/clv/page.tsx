'use client';
import { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { api } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import {
  TrendingUp,
  BarChart3,
  Activity,
  Crosshair,
  PieChart,
  BrainCircuit,
  AlertTriangle,
  Sliders,
  Gauge,
  Info,
  Layers3,
  Target,
  LineChart,
  GitCommitHorizontal,
} from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { StatCard } from '@/components/ui/stat-card';
import { PaywallCard } from '@/components/ui/paywall-card';
import { ErrorState } from '@/components/ui/error-state';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';

const AnalyticsChart = dynamic(
  () => import('@/components/ui/analytics-chart').then((mod) => mod.AnalyticsChart),
  {
    ssr: false,
    loading: () => (
      <div className="h-[300px] w-full bg-white/[0.02] rounded-2xl animate-pulse border border-white/[0.05]"></div>
    ),
  }
);

type BucketRow = {
  bucket: string;
  roi: number;
  profit: number;
  bets: number;
  win_rate: number;
};

export default function ClvPage() {
  const { subscription } = useAuth();
  const [clvData, setClvData] = useState<any[]>([]);
  const [clvSummary, setClvSummary] = useState<any>(null);
  const [performance, setPerformance] = useState<any>(null);
  const [loadingClv, setLoadingClv] = useState(true);
  const [loadingPerf, setLoadingPerf] = useState(true);
  const [errorClv, setErrorClv] = useState('');
  const [errorPerf, setErrorPerf] = useState('');
  const [bankroll, setBankroll] = useState<number>(100000);
  const [kellyF, setKellyF] = useState<number>(0.2);
  const [useMock, setUseMock] = useState<boolean>(false);

  const isPro = subscription?.can_use_pro_features;

  const fetchPerformance = async (b: number, k: number, m: boolean) => {
    setLoadingPerf(true);
    setErrorPerf('');
    try {
      const perfRes = await api.getPerformance(b, k, m);
      setPerformance(perfRes);
    } catch (err: any) {
      setErrorPerf(err.message || 'Не удалось загрузить показатели бэктеста.');
    } finally {
      setLoadingPerf(false);
    }
  };

  useEffect(() => {
    if (!isPro) {
      setLoadingClv(false);
      setLoadingPerf(false);
      return;
    }

    fetchPerformance(100000, 0.2, false);

    const fetchClv = async () => {
      try {
        const [clvRes, clvSumRes] = await Promise.all([api.getClvHistory(200), api.getClvSummary()]);
        setClvData(clvRes);
        setClvSummary(clvSumRes);
      } catch (err: any) {
        setErrorClv(err.message || 'Не удалось загрузить данные CLV.');
      } finally {
        setLoadingClv(false);
      }
    };

    fetchClv();
  }, [isPro]);

  const handleRunBacktest = () => {
    fetchPerformance(bankroll, kellyF, useMock);
  };

  const clvDistributionData = useMemo(() => {
    return clvData
      .filter((row) => row && typeof row.clv_pct === 'number')
      .map((row, idx) => ({
        date: `${idx + 1}`,
        value: Number(row.clv_pct.toFixed(2)),
      }));
  }, [clvData]);

  const monthlyRoiData = useMemo(() => {
    const historyRows = Array.isArray(performance?.history) ? performance.history : [];
    const monthMap = new Map<string, { profit: number; stake: number }>();

    historyRows.forEach((row: any) => {
      const date = String(row.date || '');
      const month = date.slice(0, 7);
      if (!month) return;

      const profit = Number(row.profit || 0);
      const stake = Number(row.stake || 0);

      const prev = monthMap.get(month) || { profit: 0, stake: 0 };
      monthMap.set(month, {
        profit: prev.profit + profit,
        stake: prev.stake + stake,
      });
    });

    return Array.from(monthMap.entries())
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([month, row]) => ({
        date: month,
        value: row.stake > 0 ? Number(((row.profit / row.stake) * 100).toFixed(2)) : 0,
      }));
  }, [performance]);

  const streaksData = useMemo(() => {
    const historyRows = Array.isArray(performance?.history) ? performance.history : [];
    if (!historyRows.length) return [];

    const result: { date: string; value: number }[] = [];
    let currentType: 'win' | 'loss' | null = null;
    let currentLength = 0;
    let currentDate = '';

    historyRows.forEach((row: any) => {
      const profit = Number(row.profit || 0);
      const nextType: 'win' | 'loss' = profit > 0 ? 'win' : 'loss';
      const date = String(row.date || '');

      if (!currentType) {
        currentType = nextType;
        currentLength = 1;
        currentDate = date;
        return;
      }

      if (currentType === nextType) {
        currentLength += 1;
        currentDate = date;
        return;
      }

      result.push({
        date: currentDate,
        value: currentType === 'win' ? currentLength : -currentLength,
      });

      currentType = nextType;
      currentLength = 1;
      currentDate = date;
    });

    if (currentType) {
      result.push({
        date: currentDate,
        value: currentType === 'win' ? currentLength : -currentLength,
      });
    }

    return result;
  }, [performance]);

  const confidenceBucketPerformance = useMemo(() => {
    const historyRows = Array.isArray(performance?.history) ? performance.history : [];
    const buckets: Record<string, { profit: number; stake: number; bets: number; wins: number }> = {
      '0-40%': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '40-55%': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '55-65%': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '65-75%': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '75-100%': { profit: 0, stake: 0, bets: 0, wins: 0 },
    };

    const getBucket = (scoreRaw: number) => {
      const score = scoreRaw * 100;
      if (score < 40) return '0-40%';
      if (score < 55) return '40-55%';
      if (score < 65) return '55-65%';
      if (score < 75) return '65-75%';
      return '75-100%';
    };

    historyRows.forEach((row: any) => {
      const score = Number(row.confidence_score);
      if (Number.isNaN(score)) return;

      const bucket = getBucket(score);
      const profit = Number(row.profit || 0);
      const stake = Number(row.stake || 0);
      const isWin = profit > 0;

      buckets[bucket].profit += profit;
      buckets[bucket].stake += stake;
      buckets[bucket].bets += 1;
      buckets[bucket].wins += isWin ? 1 : 0;
    });

    return Object.entries(buckets).map(([bucket, row]) => ({
      bucket,
      roi: row.stake > 0 ? Number(((row.profit / row.stake) * 100).toFixed(2)) : 0,
      profit: Number(row.profit.toFixed(2)),
      bets: row.bets,
      win_rate: row.bets > 0 ? Number(((row.wins / row.bets) * 100).toFixed(2)) : 0,
    }));
  }, [performance]);

  const uncertaintyBucketPerformance = useMemo(() => {
    const historyRows = Array.isArray(performance?.history) ? performance.history : [];
    const buckets: Record<string, { profit: number; stake: number; bets: number; wins: number }> = {
      '0.00-0.30': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '0.31-0.50': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '0.51-0.70': { profit: 0, stake: 0, bets: 0, wins: 0 },
      '0.71-1.00': { profit: 0, stake: 0, bets: 0, wins: 0 },
    };

    const getBucket = (score: number) => {
      if (score <= 0.3) return '0.00-0.30';
      if (score <= 0.5) return '0.31-0.50';
      if (score <= 0.7) return '0.51-0.70';
      return '0.71-1.00';
    };

    historyRows.forEach((row: any) => {
      const score = Number(row.uncertainty_score);
      if (Number.isNaN(score)) return;

      const bucket = getBucket(score);
      const profit = Number(row.profit || 0);
      const stake = Number(row.stake || 0);
      const isWin = profit > 0;

      buckets[bucket].profit += profit;
      buckets[bucket].stake += stake;
      buckets[bucket].bets += 1;
      buckets[bucket].wins += isWin ? 1 : 0;
    });

    return Object.entries(buckets).map(([bucket, row]) => ({
      bucket,
      roi: row.stake > 0 ? Number(((row.profit / row.stake) * 100).toFixed(2)) : 0,
      profit: Number(row.profit.toFixed(2)),
      bets: row.bets,
      win_rate: row.bets > 0 ? Number(((row.wins / row.bets) * 100).toFixed(2)) : 0,
    }));
  }, [performance]);

  const renderBucketTable = (title: string, icon: React.ReactNode, rows: BucketRow[]) => {
    return (
      <div className="glass p-4 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] min-w-0">
        <div className="flex items-center gap-3 mb-5 md:mb-6 min-w-0">
          <div className="bg-white/[0.05] p-2 rounded-lg border border-white/[0.05] shrink-0">{icon}</div>
          <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
            {title}
          </h2>
        </div>

        <div className="hidden md:block overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="border-b border-white/[0.05]">
              <tr>
                <th className="pb-3 font-bold uppercase tracking-widest text-[10px] text-slate-500">Bucket</th>
                <th className="pb-3 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">ROI</th>
                <th className="pb-3 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Profit</th>
                <th className="pb-3 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Bets</th>
                <th className="pb-3 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Win Rate</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.03]">
              {rows.map((row) => (
                <tr key={row.bucket}>
                  <td className="py-4 font-black text-white">{row.bucket}</td>
                  <td
                    className={`py-4 text-right font-black ${
                      row.roi > 0 ? 'text-emerald-400' : row.roi < 0 ? 'text-red-400' : 'text-slate-400'
                    }`}
                  >
                    {row.roi > 0 ? '+' : ''}
                    {row.roi.toFixed(2)}%
                  </td>
                  <td
                    className={`py-4 text-right font-black ${
                      row.profit > 0 ? 'text-emerald-400' : row.profit < 0 ? 'text-red-400' : 'text-slate-400'
                    }`}
                  >
                    {row.profit > 0 ? '+' : ''}
                    {row.profit.toFixed(0)} ₽
                  </td>
                  <td className="py-4 text-right font-mono text-slate-300">{row.bets}</td>
                  <td className="py-4 text-right font-mono text-blue-400">{row.win_rate.toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="md:hidden space-y-3">
          {rows.map((row) => (
            <div key={row.bucket} className="rounded-xl border border-white/[0.05] bg-white/[0.02] p-4">
              <div className="flex items-center justify-between gap-3 mb-3">
                <div className="font-black text-white text-sm break-words">{row.bucket}</div>
                <div
                  className={`font-black text-sm shrink-0 ${
                    row.roi > 0 ? 'text-emerald-400' : row.roi < 0 ? 'text-red-400' : 'text-slate-400'
                  }`}
                >
                  {row.roi > 0 ? '+' : ''}
                  {row.roi.toFixed(2)}%
                </div>
              </div>
              <div className="grid grid-cols-3 gap-3 text-xs">
                <div className="min-w-0">
                  <div className="text-slate-500 uppercase tracking-widest font-bold mb-1">Profit</div>
                  <div
                    className={`font-black break-words ${
                      row.profit > 0 ? 'text-emerald-400' : row.profit < 0 ? 'text-red-400' : 'text-slate-400'
                    }`}
                  >
                    {row.profit > 0 ? '+' : ''}
                    {row.profit.toFixed(0)} ₽
                  </div>
                </div>
                <div className="min-w-0">
                  <div className="text-slate-500 uppercase tracking-widest font-bold mb-1">Bets</div>
                  <div className="font-mono text-slate-300 break-words">{row.bets}</div>
                </div>
                <div className="min-w-0">
                  <div className="text-slate-500 uppercase tracking-widest font-bold mb-1">Win Rate</div>
                  <div className="font-mono text-blue-400 break-words">{row.win_rate.toFixed(1)}%</div>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    );
  };

  if (!isPro) {
    return (
      <div className="max-w-6xl mx-auto space-y-6 md:space-y-8 relative min-h-[80vh] md:min-h-[90vh] flex flex-col">
        <div className="h-48 md:h-72 bg-slate-800 rounded-2xl md:rounded-3xl opacity-20 blur-[10px] select-none pointer-events-none mt-4 md:mt-6 flex-1 border border-white/[0.1] transform-gpu backface-hidden"></div>
        <PaywallCard
          variant="overlay"
          title="PRO Аналитика"
          description="CLV tracker, backtest engine, AI risk manager и full match analytics."
          priceRub={490}
        />
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-8 md:space-y-12">
      <PageHeader
        title="CLV & Performance"
        description="Оценка эффективности, исторические метрики бэктеста и трекинг линии закрытия."
      />

      <div className="glass p-4 sm:p-5 md:p-6 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] relative overflow-hidden group min-w-0">
        <div className="flex items-center gap-3 mb-4 md:mb-6 min-w-0">
          <div className="bg-blue-500/10 p-2 rounded-lg border border-blue-500/20 shrink-0">
            <Sliders className="text-blue-400" size={18} />
          </div>
          <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
            Параметры симуляции (Backtest Engine)
          </h2>
        </div>

        <div className="mb-5 rounded-xl border border-blue-500/20 bg-blue-500/10 p-3 md:p-4 text-xs md:text-sm text-slate-200 flex items-start gap-3">
          <Info size={16} className="shrink-0 mt-0.5 text-blue-400" />
          <div className="min-w-0">
            <span className="font-black text-white">System note:</span> backtest — это системные данные модели на исторической выборке.
            <span className="block text-slate-300 mt-1">Source note: ML + Poisson + market blend.</span>
          </div>
        </div>

        {useMock && (
          <div className="bg-yellow-500/10 border border-yellow-500/30 text-yellow-400 p-3 md:p-4 rounded-xl text-xs md:text-sm mb-6 flex items-start gap-3">
            <AlertTriangle size={18} className="shrink-0 mt-0.5" />
            <p className="break-words">
              ВНИМАНИЕ: Включены моковые коэффициенты. Результаты симуляции сгенерированы искусственно и не отражают реальную доходность!
            </p>
          </div>
        )}

        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-12 gap-4 md:gap-6 items-end">
          <div className="sm:col-span-2 xl:col-span-4 min-w-0">
            <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-widest mb-2">
              Начальный банк (₽)
            </label>
            <input
              type="number"
              step="5000"
              min="1000"
              value={bankroll}
              onChange={(e) => setBankroll(Number(e.target.value))}
              className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-xl px-4 py-3 text-white focus:outline-none focus:border-blue-500/50 text-sm font-mono transition-colors"
            />
          </div>

          <div className="sm:col-span-2 xl:col-span-4 min-w-0">
            <div className="flex justify-between gap-3 mb-2">
              <label className="block text-[10px] font-bold text-slate-500 uppercase tracking-widest min-w-0 break-words">
                Множитель Келли
              </label>
              <span className="text-[10px] font-mono text-blue-400 shrink-0">{kellyF.toFixed(2)}</span>
            </div>
            <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-xl px-4 py-3 h-[46px] flex items-center">
              <input
                type="range"
                min="0.05"
                max="0.5"
                step="0.05"
                value={kellyF}
                onChange={(e) => setKellyF(Number(e.target.value))}
                className="w-full accent-blue-500 cursor-pointer"
              />
            </div>
          </div>

          <div className="xl:col-span-2 min-w-0">
            <label className="flex items-center gap-3 bg-[#0a0f1a] border border-white/[0.05] rounded-xl px-4 py-3 cursor-pointer hover:bg-white/[0.02] transition-colors h-[46px] min-w-0">
              <input
                type="checkbox"
                checked={useMock}
                onChange={(e) => setUseMock(e.target.checked)}
                className="w-4 h-4 rounded text-blue-600 focus:ring-blue-500 bg-slate-800 border-slate-700 shrink-0"
              />
              <span className="text-[11px] md:text-xs font-bold text-slate-300 uppercase tracking-wider select-none break-words">
                Мок-кэфы
              </span>
            </label>
          </div>

          <div className="xl:col-span-2 min-w-0">
            <button
              onClick={handleRunBacktest}
              disabled={loadingPerf}
              className="w-full bg-blue-600 hover:bg-blue-500 disabled:opacity-50 text-white font-bold px-4 py-3 rounded-xl transition-all shadow-[0_0_20px_rgba(37,99,235,0.3)] text-sm flex items-center justify-center gap-2 h-[46px]"
            >
              {loadingPerf ? <Activity className="animate-spin shrink-0" size={16} /> : <TrendingUp className="shrink-0" size={16} />}
              <span className="truncate">{loadingPerf ? 'Расчет...' : 'Запустить'}</span>
            </button>
          </div>
        </div>
      </div>

      {loadingPerf ? (
        <LoadingSkeleton variant="card" count={1} />
      ) : errorPerf ? (
        <ErrorState message={errorPerf} />
      ) : (
        <div className="space-y-4 md:space-y-6">
          <div className="rounded-xl border border-white/[0.05] bg-white/[0.02] px-4 py-3 text-xs md:text-sm text-slate-300 flex items-start gap-3">
            <Info size={16} className="shrink-0 mt-0.5 text-blue-400" />
            <div className="min-w-0">
              <span className="font-black text-white">Backtest / system data:</span> метрики ниже рассчитаны системным движком модели по историческим сигналам.
            </div>
          </div>

          <div className="grid grid-cols-1 min-[480px]:grid-cols-2 xl:grid-cols-5 gap-4 md:gap-6">
            <StatCard
              title="ROI (Исторический)"
              value={`${performance?.roi?.toFixed(2)}%`}
              icon={<TrendingUp />}
              trend={performance?.roi >= 0 ? 'up' : 'down'}
            />
            <StatCard
              title="Суммарный PnL"
              value={`${performance?.total_profit > 0 ? '+' : ''}${performance?.total_profit?.toFixed(0)} ₽`}
              icon={<BarChart3 />}
              trend={performance?.total_profit >= 0 ? 'up' : 'down'}
            />
            <StatCard title="Win Rate" value={`${performance?.win_rate?.toFixed(1)}%`} icon={<PieChart />} />
            <StatCard title="Выборка (Матчи)" value={performance?.total_bets} icon={<Activity />} />
            <StatCard
              title="Средний сайз"
              value={`${performance?.avg_stake?.toFixed(0)} ₽`}
              icon={<Crosshair />}
            />
          </div>
        </div>
      )}

      {performance?.equity_curve && performance.equity_curve.length > 0 && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 md:gap-8">
          <div className="glass p-4 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] premium-shadow min-w-0">
            <div className="flex items-center gap-3 mb-5 md:mb-6 min-w-0">
              <div className="bg-emerald-500/10 p-2 rounded-lg shrink-0">
                <TrendingUp className="text-emerald-400" size={20} />
              </div>
              <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
                Кривая капитала (Equity)
              </h2>
            </div>
            <AnalyticsChart data={performance.equity_curve} color="#34d399" valueSuffix=" ₽" />
          </div>

          <div className="glass p-4 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] premium-shadow min-w-0">
            <div className="flex items-center gap-3 mb-5 md:mb-6 min-w-0">
              <div className="bg-red-500/10 p-2 rounded-lg shrink-0">
                <TrendingUp className="text-red-400" size={20} />
              </div>
              <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
                Просадка (Drawdown)
              </h2>
            </div>
            <AnalyticsChart data={performance.drawdown_curve} color="#f87171" valueSuffix="%" isNegative={true} />
          </div>
        </div>
      )}

      {!loadingPerf && !errorPerf && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 md:gap-8">
          <div className="glass p-4 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] premium-shadow min-w-0">
            <div className="flex items-center gap-3 mb-5 md:mb-6 min-w-0">
              <div className="bg-cyan-500/10 p-2 rounded-lg border border-cyan-500/20 shrink-0">
                <LineChart className="text-cyan-400" size={20} />
              </div>
              <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
                Monthly ROI
              </h2>
            </div>
            {monthlyRoiData.length > 0 ? (
              <AnalyticsChart data={monthlyRoiData} color="#22d3ee" valueSuffix="%" />
            ) : (
              <div className="h-[300px] flex items-center justify-center text-slate-500 text-sm border border-dashed border-white/[0.08] rounded-2xl text-center px-4">
                Недостаточно данных для monthly ROI
              </div>
            )}
          </div>

          <div className="glass p-4 sm:p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] premium-shadow min-w-0">
            <div className="flex items-center gap-3 mb-5 md:mb-6 min-w-0">
              <div className="bg-violet-500/10 p-2 rounded-lg border border-violet-500/20 shrink-0">
                <GitCommitHorizontal className="text-violet-400" size={20} />
              </div>
              <h2 className="text-base sm:text-lg md:text-xl font-black text-white tracking-tight break-words min-w-0">
                Win/Loss Streaks
              </h2>
            </div>
            {streaksData.length > 0 ? (
              <AnalyticsChart data={streaksData} color="#a78bfa" />
            ) : (
              <div className="h-[300px] flex items-center justify-center text-slate-500 text-sm border border-dashed border-white/[0.08] rounded-2xl text-center px-4">
                Недостаточно данных для streaks
              </div>
            )}
          </div>
        </div>
      )}

      {!loadingPerf && !errorPerf && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 md:gap-8">
          {renderBucketTable(
            'Confidence Bucket Performance',
            <BrainCircuit className="text-emerald-400" size={18} />,
            confidenceBucketPerformance
          )}
          {renderBucketTable(
            'Uncertainty Bucket Performance',
            <Gauge className="text-yellow-400" size={18} />,
            uncertaintyBucketPerformance
          )}
        </div>
      )}

      {loadingClv ? (
        <div className="mt-12 md:mt-16">
          <LoadingSkeleton variant="table" />
        </div>
      ) : errorClv ? (
        <div className="mt-12 md:mt-16">
          <ErrorState message={errorClv} />
        </div>
      ) : (
        <div className="mt-12 md:mt-16 glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl min-w-0">
          <div className="p-4 sm:p-6 md:p-8 border-b border-white/[0.05] bg-[#0a0f1a]/50">
            <h2 className="text-lg sm:text-xl md:text-2xl font-black tracking-tight text-white break-words">Трекинг CLV</h2>
            <p className="text-slate-400 font-light mt-1 text-sm md:text-base">
              Оценка эффективности входа в рынок относительно линии закрытия.
            </p>
          </div>

          <div className="px-4 sm:px-6 md:px-8 py-4 border-b border-white/[0.05] bg-white/[0.02]">
            <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/10 p-3 md:p-4 text-xs md:text-sm text-slate-200 flex items-start gap-3">
              <Info size={16} className="shrink-0 mt-0.5 text-emerald-400" />
              <div className="min-w-0">
                <span className="font-black text-white">CLV / system data:</span> это системные данные модели, фиксируемые автоматически по истории входа и линии закрытия.
              </div>
            </div>
          </div>

          {clvSummary && (
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-6 p-4 sm:p-6 md:p-8 bg-white/[0.02] border-b border-white/[0.05]">
              <div className="bg-[#0a0f1a] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
                <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-1 break-words">
                  Сэмплы CLV (Матчи)
                </div>
                <div className="text-2xl md:text-3xl font-black text-white break-words">{clvSummary.total_samples}</div>
              </div>

              <div className="bg-[#0a0f1a] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
                <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-1 break-words">
                  Доля плюсового CLV
                </div>
                <div className="text-2xl md:text-3xl font-black text-blue-400 break-words">
                  {clvSummary.positive_clv_share.toFixed(1)}%
                </div>
              </div>

              <div className="bg-[#0a0f1a] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
                <div className="text-[10px] uppercase font-bold tracking-widest text-slate-500 mb-1 break-words">
                  Средний CLV
                </div>
                <div
                  className={`text-2xl md:text-3xl font-black break-words ${
                    clvSummary.avg_clv > 0
                      ? 'text-emerald-400 drop-shadow-[0_0_10px_rgba(52,211,153,0.3)]'
                      : clvSummary.avg_clv < 0
                        ? 'text-red-400'
                        : 'text-slate-400'
                  }`}
                >
                  {clvSummary.avg_clv > 0 ? '+' : ''}
                  {clvSummary.avg_clv.toFixed(2)}%
                </div>
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 p-4 sm:p-6 md:p-8 border-b border-white/[0.05] bg-[#050b14]">
            <div className="bg-[#0a0f1a] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
              <div className="flex items-center gap-3 mb-4 min-w-0">
                <div className="bg-emerald-500/10 p-2 rounded-lg border border-emerald-500/20 shrink-0">
                  <Target className="text-emerald-400" size={18} />
                </div>
                <h3 className="text-base md:text-lg font-black text-white break-words min-w-0">CLV Distribution</h3>
              </div>
              {clvDistributionData.length > 0 ? (
                <AnalyticsChart data={clvDistributionData} color="#10b981" valueSuffix="%" />
              ) : (
                <div className="h-[300px] flex items-center justify-center text-slate-500 text-sm border border-dashed border-white/[0.08] rounded-2xl text-center px-4">
                  Недостаточно данных для CLV distribution
                </div>
              )}
            </div>

            <div className="bg-[#0a0f1a] p-4 md:p-5 rounded-xl md:rounded-2xl border border-white/[0.05] min-w-0">
              <div className="flex items-center gap-3 mb-4 min-w-0">
                <div className="bg-sky-500/10 p-2 rounded-lg border border-sky-500/20 shrink-0">
                  <Layers3 className="text-sky-400" size={18} />
                </div>
                <h3 className="text-base md:text-lg font-black text-white break-words min-w-0">CLV Summary Snapshot</h3>
              </div>

              <div className="grid grid-cols-1 gap-3">
                <div className="bg-white/[0.03] rounded-xl p-4 border border-white/[0.05] flex items-center justify-between gap-3 min-w-0">
                  <span className="text-slate-400 text-sm font-bold uppercase tracking-widest min-w-0 break-words">
                    Avg CLV
                  </span>
                  <span
                    className={`font-black text-lg shrink-0 ${
                      clvSummary?.avg_clv > 0
                        ? 'text-emerald-400'
                        : clvSummary?.avg_clv < 0
                          ? 'text-red-400'
                          : 'text-slate-400'
                    }`}
                  >
                    {clvSummary?.avg_clv > 0 ? '+' : ''}
                    {Number(clvSummary?.avg_clv || 0).toFixed(2)}%
                  </span>
                </div>

                <div className="bg-white/[0.03] rounded-xl p-4 border border-white/[0.05] flex items-center justify-between gap-3 min-w-0">
                  <span className="text-slate-400 text-sm font-bold uppercase tracking-widest min-w-0 break-words">
                    Positive Share
                  </span>
                  <span className="font-black text-lg text-blue-400 shrink-0">
                    {Number(clvSummary?.positive_clv_share || 0).toFixed(1)}%
                  </span>
                </div>

                <div className="bg-white/[0.03] rounded-xl p-4 border border-white/[0.05] flex items-center justify-between gap-3 min-w-0">
                  <span className="text-slate-400 text-sm font-bold uppercase tracking-widest min-w-0 break-words">
                    Samples
                  </span>
                  <span className="font-black text-lg text-white shrink-0">
                    {Number(clvSummary?.total_samples || 0)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          <div className="hidden md:block overflow-x-auto">
            <table className="w-full text-left text-sm whitespace-nowrap">
              <thead className="bg-white/[0.02] border-b border-white/[0.05]">
                <tr>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Дата (UTC)</th>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Матч</th>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Исход</th>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">
                    Кэф (Точка входа)
                  </th>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">
                    Закрытие
                  </th>
                  <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">CLV %</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/[0.05]">
                {clvData.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="p-10 md:p-12 text-center text-slate-400 font-light text-sm md:text-lg border-dashed">
                      Данные CLV пока недоступны.
                    </td>
                  </tr>
                ) : (
                  clvData.map((row, idx) => (
                    <tr key={idx} className="hover:bg-white/[0.02] transition-colors">
                      <td className="p-4 md:p-6 text-slate-400 font-medium">{row.date}</td>
                      <td className="p-4 md:p-6 font-bold text-white text-sm md:text-base truncate max-w-[150px] md:max-w-[250px]">
                        {row.match}
                      </td>
                      <td className="p-4 md:p-6 text-center">
                        <span className="bg-white/[0.05] text-white px-2 md:px-3 py-1 md:py-1.5 rounded-lg text-[10px] md:text-xs font-black border border-white/[0.05]">
                          {row.bet}
                        </span>
                      </td>
                      <td className="p-4 md:p-6 font-mono text-slate-300 font-bold text-right text-sm md:text-base">
                        {row.taken.toFixed(2)}
                      </td>
                      <td className="p-4 md:p-6 font-mono text-slate-500 font-medium text-right text-sm md:text-base">
                        {row.closing.toFixed(2)}
                      </td>
                      <td className="p-4 md:p-6 text-right">
                        <span
                          className={`inline-block px-3 py-1 md:px-4 md:py-1.5 rounded-full font-black text-xs md:text-sm tracking-tighter ${
                            row.clv_pct > 0
                              ? 'bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 shadow-[0_0_10px_rgba(52,211,153,0.1)]'
                              : row.clv_pct < 0
                                ? 'bg-red-500/10 text-red-400 border border-red-500/20'
                                : 'bg-white/[0.05] text-slate-400 border border-white/[0.05]'
                          }`}
                        >
                          {row.clv_pct > 0 ? '+' : ''}
                          {row.clv_pct.toFixed(2)}%
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="block md:hidden divide-y divide-white/[0.05]">
            {clvData.length === 0 ? (
              <div className="p-8 text-center text-slate-400 font-light text-sm">Данные CLV недоступны.</div>
            ) : (
              clvData.map((row, idx) => (
                <div key={idx} className="p-4 sm:p-5 space-y-3 hover:bg-white/[0.02] min-w-0">
                  <div className="flex justify-between items-start gap-3">
                    <div className="font-bold text-white text-sm line-clamp-2 min-w-0 break-words">{row.match}</div>
                    <div
                      className={`font-black text-base shrink-0 ${
                        row.clv_pct > 0 ? 'text-emerald-400' : row.clv_pct < 0 ? 'text-red-400' : 'text-slate-400'
                      }`}
                    >
                      {row.clv_pct > 0 ? '+' : ''}
                      {row.clv_pct.toFixed(2)}%
                    </div>
                  </div>

                  <div className="flex flex-wrap justify-between items-center gap-2 text-xs">
                    <span className="text-slate-400 break-words">{row.date}</span>
                    <span className="font-black bg-white/[0.05] text-white px-2 py-1 rounded break-words">
                      {row.bet}
                    </span>
                  </div>

                  <div className="grid grid-cols-2 gap-3 text-xs font-mono pt-2 border-t border-white/[0.05]">
                    <span className="text-slate-300 break-words">Вход: {row.taken.toFixed(2)}</span>
                    <span className="text-slate-500 break-words text-right">Закрытие: {row.closing.toFixed(2)}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}