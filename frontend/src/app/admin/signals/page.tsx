'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Activity, Target, Coins, ShieldAlert } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { StatCard } from '@/components/ui/stat-card';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

export default function AdminSignalsPage() {
  const [summary, setSummary] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchSummary = async () => {
      try {
        const data = await api.getAdminSignalsSummary();
        setSummary(data);
      } catch (err: any) {
        setError(err.message || 'Ошибка загрузки статистики');
      } finally {
        setLoading(false);
      }
    };
    fetchSummary();
  }, []);

  if (loading) return <LoadingSkeleton variant="dashboard" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="space-y-8 md:space-y-10 max-w-7xl mx-auto">
      <PageHeader
        title="Диагностика Сигналов"
        description="Обзор работоспособности AI-модели и воронки ставок."
      />

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 md:gap-6">
         {/* Воронка */}
         <div className="glass p-6 md:p-10 rounded-[1.5rem] md:rounded-[2.5rem] border border-white/[0.05] relative overflow-hidden">
            <div className="absolute -right-10 -bottom-10 text-blue-500/5"><Activity size={250} className="w-[150px] md:w-[250px] h-[150px] md:h-[250px]"/></div>
            <h3 className="text-xl md:text-2xl font-black text-white tracking-tight mb-6 md:mb-8 relative z-10">Воронка ИИ (Risk Manager)</h3>

            <div className="space-y-5 md:space-y-6 relative z-10">
               <div>
                  <div className="flex justify-between text-xs md:text-sm mb-1.5 md:mb-2">
                     <span className="text-slate-400 font-bold uppercase tracking-widest">Всего сгенерировано</span>
                     <span className="text-white font-black">{summary.total_signals}</span>
                  </div>
                  <div className="w-full bg-white/[0.05] h-2.5 md:h-3 rounded-full overflow-hidden">
                     <div className="bg-slate-600 h-full w-full"></div>
                  </div>
               </div>

               <div>
                  <div className="flex justify-between text-xs md:text-sm mb-1.5 md:mb-2">
                     <span className="text-emerald-400 font-bold uppercase tracking-widest">Прошли фильтр</span>
                     <span className="text-emerald-400 font-black">{summary.placed_signals + summary.settled_signals}</span>
                  </div>
                  <div className="w-full bg-white/[0.05] h-2.5 md:h-3 rounded-full overflow-hidden">
                     <div className="bg-emerald-500 h-full transition-all duration-1000" style={{ width: `${((summary.placed_signals + summary.settled_signals) / (summary.total_signals || 1)) * 100}%` }}></div>
                  </div>
               </div>

               <div>
                  <div className="flex justify-between text-xs md:text-sm mb-1.5 md:mb-2">
                     <span className="text-red-400 font-bold uppercase tracking-widest">Блок (Skipped)</span>
                     <span className="text-red-400 font-black">{summary.skipped_signals}</span>
                  </div>
                  <div className="w-full bg-white/[0.05] h-2.5 md:h-3 rounded-full overflow-hidden">
                     <div className="bg-red-500 h-full transition-all duration-1000" style={{ width: `${(summary.skipped_signals / (summary.total_signals || 1)) * 100}%` }}></div>
                  </div>
               </div>
            </div>
         </div>

         {/* Статусы текущие */}
         <div className="grid grid-cols-1 gap-4 md:gap-6">
            <StatCard
               title="В ожидании (Placed)"
               value={summary.placed_signals}
               icon={<Activity />}
               description="Ставки сделаны, ожидаем CLV."
            />
            <StatCard
               title="Рассчитано (Settled)"
               value={summary.settled_signals}
               icon={<Target />}
               description="Матчи завершены, PnL обновлен."
            />
         </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 md:gap-6">
         <StatCard
            title="Тотал PnL (Банк системы)"
            value={`${summary.total_pnl > 0 ? '+' : ''}${summary.total_pnl.toFixed(0)} ₽`}
            icon={<Coins />}
            trend={summary.total_pnl >= 0 ? 'up' : 'down'}
         />
         <div className="glass p-8 md:p-10 rounded-[1.5rem] md:rounded-[2rem] flex flex-col justify-center items-center text-center border-dashed border-white/[0.1]">
            <ShieldAlert size={32} className="md:w-[40px] md:h-[40px] text-blue-500 mb-3 md:mb-4" />
            <h3 className="text-lg md:text-xl font-black text-white mb-2">CLV Engine Active</h3>
            <p className="text-slate-400 font-light text-xs md:text-sm">Данные CLV логируются в истории ставок. Подробный агрегированный дашборд CLV доступен в клиентской аналитике.</p>
         </div>
      </div>
    </div>
  );
}