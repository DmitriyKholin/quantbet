'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { CreditCard } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

export default function AdminPaymentsPage() {
  const [payments, setPayments] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const fetchPayments = async () => {
      try {
        const data = await api.getAdminPayments(100, 0);
        setPayments(data);
      } catch (err: any) {
        setError(err.message || 'Ошибка загрузки платежей');
      } finally {
        setLoading(false);
      }
    };

    fetchPayments();
  }, []);

  if (loading) return <LoadingSkeleton variant="table" />;

  if (error) return <ErrorState message={error} />;

  return (
    <div className="max-w-7xl mx-auto space-y-8 md:space-y-10">
      <PageHeader
        title="Платежи"
        description="Биллинг и история транзакций."
      />

      <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-white/[0.02] border-b border-white/[0.05]">
              <tr>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">ID Платежа</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Пользователь</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Сумма</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Тариф</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Статус</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Дата</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.02]">
              {payments.map((p) => (
                <tr key={p.id} className="hover:bg-white/[0.02] transition-colors even:bg-black/20">
                  <td className="p-4 md:p-6 text-slate-500 font-mono text-[10px] md:text-xs">
                    {p.external_payment_id.slice(0, 12)}...
                  </td>
                  <td className="p-4 md:p-6 font-bold text-white text-sm md:text-base">
                    {p.user_email}
                  </td>
                  <td className="p-4 md:p-6 font-black text-white text-base md:text-lg">
                    {p.amount} ₽
                  </td>
                  <td className="p-4 md:p-6 text-center">
                    <span className="bg-white/[0.05] px-2 py-1 rounded text-[10px] md:text-xs font-bold text-slate-300 uppercase">
                      {p.plan_name === 'free' ? 'Базовый' : 'PRO'}
                    </span>
                  </td>
                  <td className="p-4 md:p-6 text-center">
                    <span className={`px-2.5 py-1 md:px-3 md:py-1.5 rounded-full text-[8px] md:text-[10px] font-black uppercase tracking-widest border ${
                      p.status === 'succeeded'
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : p.status === 'pending'
                          ? 'bg-yellow-500/10 text-yellow-400 border-yellow-500/20'
                          : 'bg-red-500/10 text-red-400 border-red-500/20'
                    }`}>
                      {p.status === 'succeeded' ? 'Успешно' : p.status === 'pending' ? 'Ожидание' : 'Ошибка'}
                    </span>
                  </td>
                  <td className="p-4 md:p-6 text-slate-400 text-right font-medium text-xs md:text-sm">
                    {new Date(p.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}

              {payments.length === 0 && (
                <tr>
                  <td colSpan={6} className="p-10 md:p-12 text-center text-slate-500 font-light">
                    Нет истории платежей.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}