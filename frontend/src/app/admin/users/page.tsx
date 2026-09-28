'use client';
import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { Users, Lock, Unlock, ShieldCheck } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

export default function AdminUsersPage() {
  const [users, setUsers] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const fetchUsers = async () => {
    try {
      const data = await api.getAdminUsers(100, 0);
      setUsers(data);
    } catch (err: any) {
      setError(err.message || 'Ошибка загрузки пользователей');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const handleToggleBlock = async (userId: number, isActive: boolean, role: string) => {
    if (role === 'admin') {
      alert("Нельзя заблокировать администратора!");
      return;
    }
    try {
      if (isActive) {
        await api.blockUser(userId);
      } else {
        await api.unblockUser(userId);
      }
      fetchUsers();
    } catch (err: any) {
      alert(err.message || 'Ошибка изменения статуса');
    }
  };

  if (loading) return <LoadingSkeleton variant="table" />;
  if (error) return <ErrorState message={error} />;

  return (
    <div className="max-w-7xl mx-auto space-y-8 md:space-y-10">
      <PageHeader
        title="Пользователи"
        description="Управление клиентской базой."
      />
      <div className="glass rounded-[1.5rem] md:rounded-[2rem] overflow-hidden border border-white/[0.05] shadow-2xl">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm whitespace-nowrap">
            <thead className="bg-white/[0.02] border-b border-white/[0.05]">
              <tr>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">ID</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Email</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500">Провайдер</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Роль</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-center">Статус</th>
                <th className="p-4 md:p-6 font-bold uppercase tracking-widest text-[10px] text-slate-500 text-right">Действия</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/[0.02]">
              {users.map((u) => (
                <tr key={u.id} className="hover:bg-white/[0.02] transition-colors even:bg-black/20">
                  <td className="p-4 md:p-6 text-slate-500 font-mono">#{u.id}</td>
                  <td className="p-4 md:p-6 font-bold text-white text-sm md:text-base">{u.email}</td>
                  <td className="p-4 md:p-6 text-slate-400 capitalize text-xs md:text-sm">{u.auth_provider}</td>
                  <td className="p-4 md:p-6 text-center">
                    <span className={`px-2.5 py-1 md:px-3 md:py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest border ${
                      u.role === 'admin'
                        ? 'bg-red-500/10 text-red-400 border-red-500/20'
                        : 'bg-white/[0.05] text-slate-300 border-white/[0.1]'
                    }`}>
                      {u.role === 'admin' ? <span className="flex items-center justify-center gap-1"><ShieldCheck size={12}/> Админ</span> : 'Клиент'}
                    </span>
                  </td>
                  <td className="p-4 md:p-6 text-center">
                    <span className={`px-2.5 py-1 md:px-3 md:py-1.5 rounded-lg text-[10px] font-black uppercase tracking-widest border ${
                      u.is_active
                        ? 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20'
                        : 'bg-slate-800 text-slate-500 border-slate-700'
                    }`}>
                      {u.is_active ? 'Активен' : 'Заблокирован'}
                    </span>
                  </td>
                  <td className="p-4 md:p-6 text-right">
                    {u.role !== 'admin' && (
                      <button
                        onClick={() => handleToggleBlock(u.id, u.is_active, u.role)}
                        className={`inline-flex items-center gap-2 px-3 py-2 md:px-4 md:py-2 rounded-xl text-xs font-bold transition-all ${
                          u.is_active
                            ? 'bg-slate-800 hover:bg-red-900/50 text-slate-300 hover:text-red-400 border border-transparent hover:border-red-500/30'
                            : 'bg-emerald-900/30 hover:bg-emerald-600 border border-emerald-500/30 text-emerald-400 hover:text-white'
                        }`}
                      >
                        {u.is_active ? <><Lock size={14}/> Блок</> : <><Unlock size={14}/> Разблок</>}
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}