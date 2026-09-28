'use client';

import { useEffect, useState } from 'react';
import { api } from '@/lib/api';
import { MessageSquare, Mail, Calendar, Send, RefreshCw } from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';

type ContactStatus = 'new' | 'in_progress' | 'done';

export default function AdminContactsPage() {
  const [requests, setRequests] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [updatingId, setUpdatingId] = useState<number | null>(null);

  const fetchRequests = async () => {
    try {
      const data = await api.getAdminContacts(100, 0);
      setRequests(data);
    } catch (err: any) {
      setError(err.message || 'Ошибка загрузки обращений');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRequests();
  }, []);

  const handleStatusChange = async (requestId: number, status: ContactStatus) => {
    setUpdatingId(requestId);
    try {
      const updated = await api.updateAdminContactStatus(requestId, status);
      setRequests((prev) =>
        prev.map((item) => (item.id === requestId ? updated : item))
      );
    } catch (err: any) {
      alert(err.message || 'Ошибка обновления статуса');
    } finally {
      setUpdatingId(null);
    }
  };

  const getStatusClass = (status: ContactStatus) => {
    if (status === 'new') {
      return 'bg-blue-500/20 text-blue-400 border border-blue-500/30';
    }
    if (status === 'in_progress') {
      return 'bg-yellow-500/20 text-yellow-400 border border-yellow-500/30';
    }
    return 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/30';
  };

  if (loading) return <LoadingSkeleton variant="card" count={3} />;

  if (error) return <ErrorState message={error} />;

  return (
    <div className="max-w-7xl mx-auto space-y-8 md:space-y-10">
      <PageHeader
        title="Обращения"
        description="Запросы из формы контактов на сайте."
      />

      {requests.length === 0 ? (
        <div className="glass p-12 md:p-16 text-center rounded-[2rem] md:rounded-[2.5rem] text-slate-400 font-light border-dashed">
          <MessageSquare size={48} className="mx-auto mb-4 text-slate-600" />
          Новых сообщений нет.
        </div>
      ) : (
        <div className="grid gap-4 md:gap-6">
          {requests.map((r) => {
            const mailto = `mailto:${encodeURIComponent(r.email)}?subject=${encodeURIComponent(`Re: QuantBet contact request #${r.id}`)}`;

            return (
              <div
                key={r.id}
                className="glass p-6 md:p-8 rounded-[1.5rem] md:rounded-[2rem] border border-white/[0.05] relative overflow-hidden group hover:bg-white/[0.03] transition-colors"
              >
                <div className="flex flex-col xl:flex-row xl:items-start justify-between gap-4 md:gap-6">
                  <div className="min-w-0">
                    <h3 className="text-xl md:text-2xl font-black text-white mb-2">{r.name}</h3>
                    <div className="flex flex-wrap items-center gap-3 md:gap-4 text-xs md:text-sm text-slate-400">
                      <span className="flex items-center gap-1.5 break-all">
                        <Mail size={14} className="text-blue-400" /> {r.email}
                      </span>
                      <span className="flex items-center gap-1.5">
                        <Calendar size={14} /> {new Date(r.created_at).toLocaleString()}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-col sm:flex-row xl:flex-col gap-3 xl:min-w-[260px]">
                    <span
                      className={`px-2.5 py-1 md:px-3 md:py-1 rounded-md text-[10px] font-black uppercase tracking-widest w-fit ${getStatusClass(
                        r.status
                      )}`}
                    >
                      {r.status}
                    </span>
                    <select
                      value={r.status}
                      onChange={(e) => handleStatusChange(r.id, e.target.value as ContactStatus)}
                      disabled={updatingId === r.id}
                      className="bg-black/30 border border-white/[0.08] text-white rounded-xl px-3 py-2 text-sm outline-none focus:border-blue-500/40 disabled:opacity-60"
                    >
                      <option value="new">new</option>
                      <option value="in_progress">in_progress</option>
                      <option value="done">done</option>
                    </select>
                    <a
                      href={mailto}
                      className="inline-flex items-center justify-center gap-2 px-4 py-2 rounded-xl text-sm font-bold bg-blue-600 hover:bg-blue-500 text-white transition-colors"
                    >
                      <Send size={14} />
                      quick reply
                    </a>
                    {updatingId === r.id && (
                      <div className="inline-flex items-center gap-2 text-xs text-slate-400">
                        <RefreshCw size={12} className="animate-spin" />
                        Обновление...
                      </div>
                    )}
                  </div>
                </div>
                <div className="mt-4 md:mt-6 p-4 md:p-6 bg-black/30 rounded-xl md:rounded-2xl border border-white/[0.02] text-slate-300 font-light leading-relaxed whitespace-pre-wrap text-sm md:text-base">
                  {r.message}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}