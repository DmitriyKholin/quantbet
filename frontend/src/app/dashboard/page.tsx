'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { TrendingUp, Activity, Target, Coins, Crown, BrainCircuit, Gem, History, LineChart } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { StatCard } from '@/components/ui/stat-card';
import { PaywallCard } from '@/components/ui/paywall-card';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { Section } from '@/components/ui/section';
import { OnboardingCard } from '@/components/ui/onboarding-card';
export default function Dashboard() {
  const { subscription } = useAuth();
  const [summary, setSummary] = useState<any>(null);
  const [valueBets, setValueBets] = useState<any[]>([]);
  const [history, setHistory] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [showOnboarding, setShowOnboarding] = useState(false);
  useEffect(() => {
    const fetchData = async () => {
      try {
        const [sumRes, betsRes, histRes] = await Promise.all([
          api.getSummary(),
          api.getValueBets(3),
          api.getHistory(5)
        ]);
        setSummary(sumRes);
        setValueBets(betsRes);
        setHistory(histRes);
        const dismissed = localStorage.getItem('qb_onboarding_dismissed');
        if (dismissed !== 'true' && (betsRes.length === 0 || histRes.length < 5)) {
          setShowOnboarding(true);
        }
      } catch (error) {
        console.error("Failed to load dashboard data", error);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);
  const handleDismissOnboarding = () => {
    localStorage.setItem('qb_onboarding_dismissed', 'true');
    setShowOnboarding(false);
  };
  if (loading) return <LoadingSkeleton variant="dashboard" />;
  const isPro =
    subscription?.can_use_pro_features === true ||
    subscription?.status === 'pro' ||
    subscription?.role === 'admin';
  return (
    <div className="space-y-8 md:space-y-12 max-w-7xl mx-auto relative">
      <div className="absolute top-0 right-0 w-[300px] md:w-[500px] h-[300px] md:h-[500px] bg-blue-600/5 blur-[80px] md:blur-[120px] rounded-full pointer-events-none mix-blend-screen"></div>
      <PageHeader
        title="Сводка системы"
        description="Ключевые показатели эффективности (KPI) в реальном времени."
      />

      {showOnboarding && (
        <OnboardingCard
          onDismiss={handleDismissOnboarding}
          steps={[
            {
              icon: <Gem size={20} />,
              title: "Рыночные неэффективности",
              description: "В разделе 'Value Bets' появляются матчи с подтвержденным математическим перевесом (Edge) над линией букмекера."
            },
            {
              icon: <Crown size={20} />,
              title: "PRO Лицензия",
              description: "Открывает AI-анализ рисков (травмы, мотивация, хаос), трекинг CLV и доступ ко всем прогнозам без задержек."
            },
            {
              icon: <History size={20} />,
              title: "История транзакций",
              description: "Аудируемый лог всех ордеров системы. Мы не скрываем минусы, наша цель — бить дистанцию."
            },
            {
              icon: <LineChart size={20} />,
              title: "Аналитика",
              description: "Графики доходности (PnL), просадки и глубокая оценка Closing Line Value для профессиональной оценки."
            }
          ]}
        />
      )}
      {!isPro && (
        <PaywallCard
          variant="inline"
          title="Перейдите на квантовый уровень"
          priceRub={summary?.pro_price_rub || 490}
        />
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 md:gap-6">
        <StatCard
          title="Лицензия"
          value={isPro ? 'PRO' : 'Base'}
          icon={<Crown />}
          description={isPro && summary?.active_until ? `До: ${new Date(summary.active_until).toLocaleDateString()}` : undefined}
        />
        <StatCard
          title="Ордеров (Total)"
          value={summary?.system_total_signals || 0}
          icon={<Activity />}
        />
        <StatCard
          title="Исполнено (Settled)"
          value={summary?.settled_count || 0}
          icon={<Target />}
        />
        <StatCard
          title="Совокупный PnL"
          value={`${summary?.system_total_pnl > 0 ? '+' : ''}${summary?.system_total_pnl?.toFixed(0) || 0} ₽`}
          icon={<Coins />}
          trend={summary?.system_total_pnl >= 0 ? 'up' : 'down'}
        />
        <StatCard
          title="Средний CLV"
          value={`${((summary?.avg_clv || 0) * 100).toFixed(2)}%`}
          icon={<TrendingUp />}
          trend={(summary?.avg_clv || 0) > 0 ? 'up' : 'neutral'}
        />
      </div>
      <div className="grid lg:grid-cols-2 gap-8">
        <Section title="Обнаруженные +EV ситуации">
          <div className="space-y-4 flex-1">
            {valueBets.length === 0 ? (
              <div className="glass p-6 md:p-10 rounded-[2rem] text-slate-400 text-center border-dashed border-white/[0.1] h-full flex items-center justify-center font-light text-sm md:text-base">
                Активных неэффективностей (Value Bets) на данный момент не найдено.
              </div>
            ) : (
              valueBets.map((bet, idx) => (
                <div key={idx} className="glass p-5 md:p-6 rounded-[1.5rem] md:rounded-2xl flex flex-col sm:flex-row justify-between sm:items-center gap-4 hover:border-blue-500/30 hover:bg-[#0a0f1a] transition-all cursor-default group">
                  <div>
                    <div className="font-black text-lg md:text-xl mb-1 md:mb-2 text-white group-hover:text-blue-100 transition-colors">{bet.match_name}</div>
                    <div className="flex items-center gap-3">
                      <span className="text-[10px] md:text-xs font-black uppercase tracking-widest text-slate-950 bg-white px-2 py-1 md:px-2.5 md:py-1 rounded-md">{bet.bet_type}</span>
                      <span className="text-xs md:text-sm font-mono text-slate-300">@ {bet.available_odd.toFixed(2)}</span>
                    </div>
                  </div>
                  <div className="sm:text-right border-t sm:border-t-0 border-white/[0.05] pt-3 sm:pt-0">
                    <div className="text-emerald-400 font-black text-xl md:text-2xl drop-shadow-[0_0_10px_rgba(52,211,153,0.2)]">+{((bet.edge) * 100).toFixed(1)}% EDGE</div>
                    <div className="text-[10px] md:text-xs text-blue-400 flex items-center justify-start sm:justify-end gap-1.5 mt-1 font-bold"><BrainCircuit size={12} className="md:w-[14px] md:h-[14px]"/> Модель: {(bet.final_prob * 100).toFixed(1)}%</div>
                  </div>
                </div>
              ))
            )}
          </div>
        </Section>

        <Section title="Лог транзакций">
          <div className="glass rounded-[1.5rem] md:rounded-3xl overflow-hidden flex-1 flex flex-col">
            <div className="hidden sm:block overflow-x-auto flex-1">
              <table className="w-full text-left text-sm whitespace-nowrap">
                <thead className="bg-white/[0.02] border-b border-white/[0.05]">
                  <tr>
                    <th className="p-4 md:p-5 font-bold uppercase tracking-widest text-[10px] text-slate-500">Матч</th>
                    <th className="p-4 md:p-5 font-bold uppercase tracking-widest text-[10px] text-slate-500">Исход</th>
                    <th className="p-4 md:p-5 font-bold uppercase tracking-widest text-[10px] text-slate-500">Статус</th>
                    <th className="p-4 md:p-5 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">PnL</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.05]">
                  {history.length === 0 ? (
                    <tr>
                      <td colSpan={4} className="p-8 md:p-10 text-center text-slate-400 font-light border-dashed">Транзакции отсутствуют.</td>
                    </tr>
                  ) : (
                    history.map((item, idx) => (
                      <tr key={idx} className="hover:bg-white/[0.02] transition-colors">
                        <td className="p-4 md:p-5 font-bold text-white truncate max-w-[150px]">{item.match_name}</td>
                        <td className="p-4 md:p-5">
                          <span className="text-[10px] md:text-xs font-black bg-white/[0.05] text-slate-300 px-2 py-1 rounded">{item.bet_type}</span>
                        </td>
                        <td className="p-4 md:p-5">
                          <span className={`px-2 py-1 md:px-3 md:py-1.5 rounded-full text-[8px] md:text-[10px] font-black uppercase tracking-widest ${item.status === 'settled' ? 'bg-white/[0.05] text-slate-400 border border-white/[0.1]' : 'bg-blue-500/10 text-blue-400 border border-blue-500/20'}`}>
                            {item.status === 'settled' ? 'Рассчитан' : item.status === 'placed' ? 'В игре' : 'Отменен'}
                          </span>
                        </td>
                        <td className={`p-4 md:p-5 text-right font-black text-base md:text-lg ${item.pnl > 0 ? 'text-emerald-400' : item.pnl < 0 ? 'text-red-400' : 'text-slate-500'}`}>
                          {item.pnl !== null ? (item.pnl > 0 ? `+${item.pnl.toFixed(0)}` : item.pnl.toFixed(0)) : 'Ожидание'}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            <div className="block sm:hidden divide-y divide-white/[0.05]">
              {history.length === 0 ? (
                <div className="p-8 text-center text-slate-400 font-light text-sm">Транзакции отсутствуют.</div>
              ) : (
                history.map((item, idx) => (
                  <div key={idx} className="p-4 space-y-3">
                    <div className="flex justify-between items-start gap-2">
                      <div className="font-bold text-white text-sm line-clamp-2">{item.match_name}</div>
                      <div className={`text-right font-black text-base shrink-0 ${item.pnl > 0 ? 'text-emerald-400' : item.pnl < 0 ? 'text-red-400' : 'text-slate-500'}`}>
                        {item.pnl !== null ? (item.pnl > 0 ? `+${item.pnl.toFixed(0)}` : item.pnl.toFixed(0)) : 'Ожидание'}
                      </div>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-[10px] font-black bg-white/[0.05] text-slate-300 px-2 py-1 rounded">{item.bet_type}</span>
                      <span className={`px-2 py-1 rounded-full text-[8px] font-black uppercase tracking-widest ${item.status === 'settled' ? 'bg-white/[0.05] text-slate-400 border border-white/[0.1]' : 'bg-blue-500/10 text-blue-400 border border-blue-500/20'}`}>
                        {item.status === 'settled' ? 'Рассчитан' : item.status === 'placed' ? 'В игре' : 'Отменен'}
                      </span>
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>
        </Section>
      </div>
      {/* Убран сломанный блок предпросмотра CLV, теперь тут только PaywallCard */}
      {!isPro && (
        <div className="mt-8 md:mt-12 space-y-6">
          <PaywallCard
            variant="inline"
            title="Аналитика заблокирована"
            description="Разблокируйте графики доходности, CLV-метрики и расширенную квантовую аналитику."
            priceRub={summary?.pro_price_rub || 490}
          />
        </div>
      )}
    </div>
  );
}
