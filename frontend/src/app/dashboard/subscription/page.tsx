'use client';
import { useState, useEffect } from 'react';
import { api } from '@/lib/api';
import { useAuth } from '@/contexts/AuthContext';
import { Check, ShieldCheck, Zap, RefreshCw, Clock3, BrainCircuit, Target, TrendingUp, LineChart, CalendarClock } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { Button } from '@/components/ui/button';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
const proFeatures = [
  {
    icon: <BrainCircuit size={16} className="text-blue-400" />,
    title: 'AI risk manager',
    description: 'Контекст матча, травмы, хаос, confidence и lineup risk.',
  },
  {
    icon: <Target size={16} className="text-emerald-400" />,
    title: 'CLV tracker',
    description: 'Контроль качества входа против closing line и системный аудит перевеса.',
  },
  {
    icon: <TrendingUp size={16} className="text-cyan-400" />,
    title: 'Backtest engine',
    description: 'Историческая симуляция стратегии: ROI, PnL, drawdown и equity.',
  },
  {
    icon: <LineChart size={16} className="text-violet-400" />,
    title: 'Full match analytics',
    description: 'Полный матч-аналитический слой: вероятности, divergence, edge и score matrix.',
  },
  {
    icon: <CalendarClock size={16} className="text-blue-300" />,
    title: 'Upcoming match deep context',
    description: 'Глубокий AI-контекст по будущим матчам до выхода и движения линии.',
  },
];
export default function SubscriptionPage() {
  const { subscription, reloadUser } = useAuth();
  const [loadingCheckout, setLoadingCheckout] = useState(false);
  const [loadingRefreshStatus, setLoadingRefreshStatus] = useState(false);
  const [billingHistory, setBillingHistory] = useState<any[]>([]);
  const [refreshMessage, setRefreshMessage] = useState('');
  const [refreshError, setRefreshError] = useState('');
  const [isPaymentProcessing, setIsPaymentProcessing] = useState(false);
  const loadBillingHistory = async () => {
    try {
      const data = await api.getBillingHistory();
      setBillingHistory(data);
      const latestPayment = data?.[0];
      setIsPaymentProcessing(latestPayment?.status === 'pending');
    } catch (err) {
      console.error('Failed to load billing history', err);
    }
  };
  useEffect(() => {
    loadBillingHistory();
  }, []);
  const handleUpgrade = async () => {
    setLoadingCheckout(true);
    setRefreshError('');
    setRefreshMessage('');
    try {
      const res = await api.createCheckout('pro');
      window.location.href = res.checkout_url;
    } catch (error: any) {
      alert(error.message || 'Ошибка создания сессии оплаты');
      setLoadingCheckout(false);
    }
  };
  const handleRefreshPaymentStatus = async () => {
    setLoadingRefreshStatus(true);
    setRefreshError('');
    setRefreshMessage('');
    try {
      const res = await api.refreshBillingStatus();
      setRefreshMessage(res?.message || 'Статус оплаты обновлен.');
      setIsPaymentProcessing(Boolean(res?.is_processing));
      await Promise.all([
        loadBillingHistory(),
        reloadUser(),
      ]);
    } catch (error: any) {
      setRefreshError(error.message || 'Не удалось обновить статус оплаты');
    } finally {
      setLoadingRefreshStatus(false);
    }
  };
  if (!subscription) return <LoadingSkeleton variant="card" />;
  const isPro = subscription.can_use_pro_features;
  const isExpired = subscription.plan_name === 'pro' && !subscription.is_active;
  const showUpgradeCard = !isPro || isExpired;
  const latestPayment = billingHistory[0];
  const latestPaymentPending = latestPayment?.status === 'pending';
  return (
    <div className="max-w-5xl mx-auto space-y-8 md:space-y-12">
      <PageHeader
        title="Управление лицензией"
        description="Статус доступа и биллинг."
      />
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-12 flex flex-col md:flex-row justify-between items-start md:items-center gap-6 md:gap-8 glow-border border-white/[0.05]">
        <div>
          <div className="text-[10px] text-slate-500 font-bold uppercase tracking-widest mb-2 md:mb-3">Текущий статус</div>
          <div className="text-3xl md:text-5xl font-black uppercase tracking-tighter text-white flex items-center gap-3 md:gap-4">
            {subscription.plan_name === 'free' ? 'Базовая' : 'PRO'}
            {isPro && <ShieldCheck className="text-blue-500 drop-shadow-[0_0_10px_rgba(59,130,246,0.5)] md:w-[40px] md:h-[40px]" size={28} />}
          </div>
          {subscription.active_until && (
            <div className="mt-4 text-xs md:text-sm text-slate-400 font-light border-t border-white/[0.05] pt-3 md:pt-4 inline-flex flex-col sm:flex-row sm:items-center gap-2 sm:gap-3 w-full sm:w-auto">
              <span>Действует до: <strong className="text-white">{new Date(subscription.active_until).toLocaleDateString()}</strong></span>
              {subscription.days_left !== null && <span className="text-blue-400 font-bold bg-blue-500/10 px-2 py-1 rounded w-fit">Осталось {subscription.days_left} дней</span>}
            </div>
          )}
        </div>
        <div className="w-full md:w-auto mt-2 md:mt-0">
          <div
            className={`px-4 py-2 md:px-6 md:py-3 rounded-xl md:rounded-2xl text-xs md:text-sm font-black uppercase tracking-widest border shadow-lg text-center md:text-left ${
              subscription.is_active
                ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20 shadow-[0_0_20px_rgba(52,211,153,0.1)]'
                : 'bg-red-500/10 text-red-400 border-red-500/20 shadow-[0_0_20px_rgba(248,113,113,0.1)]'
            }`}
          >
            {subscription.is_active ? 'Лицензия Активна' : 'Доступ Истек'}
          </div>
        </div>
      </div>
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] p-6 md:p-8 border border-blue-500/20">
        <div className="flex items-center gap-2 mb-5 md:mb-6">
          <ShieldCheck size={16} className="text-blue-400" />
          <h2 className="text-lg md:text-2xl font-black text-white tracking-tight uppercase">
            Pro feature matrix
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4 md:gap-5">
          {proFeatures.map((feature) => (
            <div
              key={feature.title}
              className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4 md:p-5"
            >
              <div className="flex items-center gap-2 mb-2">
                {feature.icon}
                <h3 className="text-sm md:text-base font-black text-white tracking-tight">
                  {feature.title}
                </h3>
              </div>
              <p className="text-xs md:text-sm text-slate-400 font-light leading-relaxed">
                {feature.description}
              </p>
            </div>
          ))}
        </div>
      </div>
      {(latestPaymentPending || isPaymentProcessing) && (
        <div className="rounded-[1.5rem] md:rounded-[2rem] border border-yellow-500/20 bg-yellow-500/10 p-5 md:p-6">
          <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 md:gap-6">
            <div className="flex items-start gap-3">
              <div className="bg-yellow-500/10 p-2 rounded-lg border border-yellow-500/20 shrink-0">
                <Clock3 className="text-yellow-400" size={18} />
              </div>
              <div>
                <div className="text-white font-black text-lg md:text-xl tracking-tight mb-1">
                  Платеж в обработке
                </div>
                <p className="text-slate-300 text-sm md:text-base leading-relaxed font-light">
                  Если billing webhook задержался, нажмите кнопку ниже, чтобы вручную обновить статус оплаты.
                </p>
              </div>
            </div>
            <Button
              onClick={handleRefreshPaymentStatus}
              isLoading={loadingRefreshStatus}
              variant="ghost"
              className="w-full md:w-auto"
              icon={!loadingRefreshStatus ? <RefreshCw size={16} /> : undefined}
            >
              Обновить статус оплаты
            </Button>
          </div>
          {refreshMessage && (
            <div className="mt-4 rounded-xl border border-blue-500/20 bg-blue-500/10 px-4 py-3 text-sm text-slate-200">
              {refreshMessage}
            </div>
          )}
          {refreshError && (
            <div className="mt-4">
              <ErrorState message={refreshError} />
            </div>
          )}
        </div>
      )}
      {showUpgradeCard && (
        <div className="bg-gradient-to-br from-blue-900/40 via-indigo-900/20 to-[#030712] border border-blue-500/30 rounded-[2rem] md:rounded-[3rem] p-8 md:p-16 relative overflow-hidden premium-shadow group">
          <div className="absolute -right-10 -top-10 md:-right-20 md:-top-20 opacity-10 group-hover:opacity-20 transition-opacity duration-700 pointer-events-none mix-blend-screen text-blue-400">
            <Zap size={250} className="md:w-[400px] md:h-[400px]" />
          </div>
          <h2 className="text-3xl md:text-5xl font-black mb-4 tracking-tighter text-white relative z-10">
            {isExpired ? 'Продлить PRO доступ' : 'Активация профессиональной лицензии'}
          </h2>
          <p className="text-slate-300 text-base md:text-xl mb-8 md:mb-12 max-w-3xl relative z-10 font-light leading-relaxed">
            PRO — это не просто больше функций. Это доступ к пяти ключевым модулям: AI risk manager, CLV tracker, backtest engine, full match analytics и upcoming match deep context.
          </p>
          <div className="grid lg:grid-cols-2 gap-8 md:gap-12 relative z-10">
            <ul className="space-y-4 md:space-y-6">
              {[
                'AI risk manager',
                'CLV tracker',
                'Backtest engine',
                'Full match analytics',
                'Upcoming match deep context',
              ].map((benefit, i) => (
                <li key={i} className="flex items-start md:items-center gap-3 md:gap-4 text-slate-200 text-sm md:text-lg font-light">
                  <div className="bg-blue-500/20 p-1.5 rounded-full border border-blue-500/30 shrink-0 mt-0.5 md:mt-0">
                    <Check size={14} className="md:w-[18px] md:h-[18px] text-blue-400" />
                  </div>
                  {benefit}
                </li>
              ))}
            </ul>
            <div className="flex flex-col justify-center items-start lg:items-end border-t lg:border-t-0 lg:border-l border-white/[0.1] pt-8 lg:pt-0 lg:pl-12">
              <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-white/[0.05] border border-white/[0.05] text-slate-300 text-[10px] md:text-xs font-bold uppercase tracking-widest mb-4">
                Ежемесячная оплата
              </div>
              <div className="text-5xl md:text-7xl font-black text-white tracking-tighter mb-6 md:mb-8 drop-shadow-md flex items-end gap-2">
                490 ₽
                <span className="text-lg md:text-2xl font-light text-slate-500 mb-1 md:mb-2">/мес</span>
              </div>
              <div className="flex flex-col gap-3 w-full lg:w-auto">
                <Button
                  onClick={handleUpgrade}
                  isLoading={loadingCheckout}
                  variant="secondary"
                  className="w-full lg:w-auto text-sm md:text-base py-3 md:py-4"
                >
                  {isExpired ? 'Продлить лицензию' : 'Перейти на PRO'}
                </Button>
                <Button
                  onClick={handleRefreshPaymentStatus}
                  isLoading={loadingRefreshStatus}
                  variant="ghost"
                  className="w-full lg:w-auto text-sm md:text-base"
                  icon={!loadingRefreshStatus ? <RefreshCw size={16} /> : undefined}
                >
                  Обновить статус оплаты
                </Button>
              </div>
            </div>
          </div>
        </div>
      )}
      {refreshMessage && !(latestPaymentPending || isPaymentProcessing) && (
        <div className="rounded-xl border border-blue-500/20 bg-blue-500/10 px-4 py-3 text-sm text-slate-200">
          {refreshMessage}
        </div>
      )}
      {refreshError && !(latestPaymentPending || isPaymentProcessing) && (
        <ErrorState message={refreshError} />
      )}
      {billingHistory.length > 0 && (
        <div className="mt-12 md:mt-16">
          <h2 className="text-xl md:text-2xl font-black mb-4 md:mb-6 tracking-tight text-white">История платежей</h2>
          <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-lg">
            <div className="hidden sm:block overflow-x-auto">
              <table className="w-full text-left text-sm whitespace-nowrap">
                <thead className="bg-white/[0.02] border-b border-white/[0.05]">
                  <tr>
                    <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Дата</th>
                    <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Сумма</th>
                    <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Лицензия</th>
                    <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Статус</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.02]">
                  {billingHistory.map((item, idx) => (
                    <tr key={idx} className="hover:bg-white/[0.02] transition-colors even:bg-black/20">
                      <td className="p-4 md:p-6 text-slate-300 font-light text-sm md:text-base">
                        {new Date(item.created_at).toLocaleDateString()}
                      </td>
                      <td className="p-4 md:p-6 font-black text-white text-base md:text-lg">{item.amount} ₽</td>
                      <td className="p-4 md:p-6 uppercase text-slate-300 font-bold text-xs md:text-sm">
                        {item.plan_name === 'free' ? 'Базовая' : 'PRO'}
                      </td>
                      <td className="p-4 md:p-6">
                        <span
                          className={`px-3 md:px-4 py-1 md:py-1.5 rounded-full text-[8px] md:text-[10px] font-black tracking-widest uppercase border ${
                            item.status === 'succeeded'
                              ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                              : item.status === 'pending'
                                ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20'
                                : 'bg-red-500/10 text-red-400 border-red-500/20'
                          }`}
                        >
                          {item.status === 'succeeded' ? 'Успешно' : item.status === 'pending' ? 'Ожидание' : 'Ошибка'}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="block sm:hidden divide-y divide-white/[0.05]">
              {billingHistory.map((item, idx) => (
                <div key={idx} className="p-5 flex justify-between items-center hover:bg-white/[0.02]">
                  <div>
                    <div className="font-black text-white text-lg mb-1">{item.amount} ₽</div>
                    <div className="text-xs text-slate-400">
                      {new Date(item.created_at).toLocaleDateString()} &middot; {item.plan_name === 'free' ? 'БАЗОВАЯ' : 'PRO'}
                    </div>
                  </div>
                  <div>
                    <span
                      className={`px-2.5 py-1 rounded-full text-[8px] font-black tracking-widest uppercase border ${
                        item.status === 'succeeded'
                          ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                          : item.status === 'pending'
                            ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20'
                            : 'bg-red-500/10 text-red-400 border-red-500/20'
                      }`}
                    >
                      {item.status === 'succeeded' ? 'Успешно' : item.status === 'pending' ? 'Ожидание' : 'Ошибка'}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
