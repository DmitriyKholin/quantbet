'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Users, CreditCard, Activity, Coins } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { StatCard } from '@/components/ui/stat-card';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

export default function AdminOverviewPage() {
  const [signalsSummary, setSignalsSummary] = useState<any>(null);
  const [usersCount, setUsersCount] = useState<number>(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [signals, usersRes] = await Promise.all([
          api.getAdminSignalsSummary(),
          api.getAdminUsers(100, 0),
        ]);
        setSignalsSummary(signals);
        setUsersCount(usersRes.length);
      } catch (err: any) {
        setError(err.message || 'Ошибка загрузки данных админки');
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, []);

  if (loading) return <LoadingSkeleton variant="dashboard" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="space-y-8 md:space-y-10 max-w-7xl mx-auto relative">
      <div className="absolute top-0 right-0 w-[200px] md:w-[400px] h-[200px] md:h-[400px] bg-red-600/10 blur-[80px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>
      <PageHeader
        title="Обзор системы"
        description="Глобальная статистика и бизнес-показатели терминала."
      />

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6 relative z-10">
        <StatCard
          title="Пользователи"
          value={usersCount}
          icon={<Users />}
          description="Всего регистраций"
        />
        <StatCard
          title="Сгенерировано"
          value={signalsSummary?.total_signals || 0}
          icon={<Activity />}
          description="Исторические решения ИИ"
        />
        <StatCard
          title="В работе (Placed)"
          value={signalsSummary?.placed_signals || 0}
          icon={<CreditCard />}
          description="Прошли AI-фильтр"
        />
        <StatCard
          title="Системный PnL"
          value={`${signalsSummary?.total_pnl > 0 ? '+' : ''}${signalsSummary?.total_pnl?.toFixed(0) || 0} ₽`}
          icon={<Coins />}
          trend={signalsSummary?.total_pnl >= 0 ? 'up' : 'down'}
          description="Прибыль виртуального банка"
        />
      </div>

      <div className="glass p-8 md:p-12 rounded-[1.5rem] md:rounded-[2.5rem] mt-8 md:mt-10 text-center border-dashed border-white/[0.1] relative z-10">
         <div className="bg-white/[0.05] p-3 md:p-4 rounded-full mb-4 md:mb-6 inline-block">
            <Activity size={28} className="md:w-[32px] md:h-[32px] text-slate-500" />
         </div>
         <h3 className="text-xl md:text-2xl font-black text-white mb-2">Детализированные графики в разработке</h3>
         <p className="text-slate-400 font-light text-sm md:text-base">Для более детальной работы используйте боковое меню для перехода к конкретным сущностям БД.</p>
      </div>
    </div>
  );
}