'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { ShieldCheck, Award } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

export default function AdminSubscriptionsPage() {
  const [subs, setSubs] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [grantingId, setGrantingId] = useState<number | null>(null);

  const fetchSubs = async () => {
    try {
      const data = await api.getAdminSubscriptions(100, 0);
      setSubs(data);
    } catch (err: any) {
      setError(err.message || 'Ошибка загрузки подписок');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSubs();
  }, []);

  const handleGrantPro = async (userId: number) => {
    if (!window.confirm('Выдать пользователю PRO на 30 дней бесплатно?')) return;
    setGrantingId(userId);
    try {
      await api.grantProToUser(userId, 30);
      await fetchSubs();
      alert('PRO успешно выдано!');
    } catch (err: any) {
      alert(err.message || 'Ошибка выдачи подписки');
    } finally {
      setGrantingId(null);
    }
  };

  if (loading) return <LoadingSkeleton variant="table" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="max-w-7xl mx-auto space-y-8 md:space-y-10">
      <PageHeader
        title="Подписки"
        description="Ручное управление доступом к квантовому терминалу."
      />
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-white/[0.02] border-b border-white/[0.05]">
              <tr>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">ID Подписки</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Email пользователя</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Тариф</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Действует до</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Действие</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.02]">
              {subs.map((s) => {
                const isPro = s.plan_name === 'pro';
                return (
                  <tr key={s.id} className="hover:bg-white/[0.02] transition-colors even:bg-black/20">
                    <td className="p-4 md:p-6 text-slate-500 font-mono">#{s.id}</td>
                    <td className="p-4 md:p-6 font-bold text-white text-sm md:text-base">{s.user_email}</td>
                    <td className="p-4 md:p-6 text-center">
                      <span className={`px-2.5 py-1 md:px-3 md:py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest border inline-flex items-center gap-1 ${
                        isPro
                          ? 'bg-blue-500/10 text-blue-400 border-blue-500/20'
                          : 'bg-white/[0.05] text-slate-400 border-white/[0.1]'
                      }`}>
                        {isPro && <ShieldCheck size={12}/>}
                        {s.plan_name === 'free' ? 'Базовая' : 'PRO'}
                      </span>
                    </td>
                    <td className="p-4 md:p-6 text-slate-300 font-medium text-xs md:text-sm">
                      {s.active_until ? new Date(s.active_until).toLocaleString() : 'Бессрочно (Free)'}
                    </td>
                    <td className="p-4 md:p-6 text-right">
                      <button
                        onClick={() => handleGrantPro(s.user_id)}
                        disabled={grantingId === s.user_id}
                        className="inline-flex items-center justify-center gap-2 px-3 py-2 md:px-4 md:py-2 rounded-xl text-xs font-bold transition-all bg-white/[0.05] hover:bg-blue-600 text-white border border-white/[0.1] hover:border-transparent disabled:opacity-50"
                      >
                        <Award size={14}/> {grantingId === s.user_id ? 'Выдача...' : '+30 дн. PRO'}
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}