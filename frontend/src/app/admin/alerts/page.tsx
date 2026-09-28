'use client';

import React from 'react';
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import {
  Bell, ShieldAlert, AlertTriangle, CheckCircle2, RefreshCw, KeyRound, Gauge, Wrench,
} from 'lucide-react';
import { PageHeader } from '@/components/ui/page-header';
import { StatCard } from '@/components/ui/stat-card';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { formatDate } from '@/components/admin/video-status';
import type { SystemAlert } from '@/types/video';

const SEVERITY: Record<string, { label: string; badge: string; card: string }> = {
  critical: {
    label: 'Critical',
    badge: 'text-red-400 bg-red-500/10 border-red-500/20',
    card: 'border-red-500/20 bg-red-500/[0.03]',
  },
  warning: {
    label: 'Warning',
    badge: 'text-amber-400 bg-amber-500/10 border-amber-500/20',
    card: 'border-amber-500/20 bg-amber-500/[0.02]',
  },
};

const CATEGORY: Record<string, { label: string; icon: React.ReactNode }> = {
  quota_hit: { label: 'Квота исчерпана', icon: <Gauge size={14} /> },
  token_dead: { label: 'Токен мёртв', icon: <KeyRound size={14} /> },
  token_expiring: { label: 'Токен истекает', icon: <KeyRound size={14} /> },
};

function severityMeta(s: string) {
  return SEVERITY[(s || '').toLowerCase()] || {
    label: s || '—',
    badge: 'text-slate-300 bg-white/[0.05] border-white/[0.1]',
    card: 'border-white/[0.05]',
  };
}

function categoryMeta(c: string) {
  return CATEGORY[(c || '').toLowerCase()] || { label: c || '—', icon: <Bell size={14} /> };
}

export default function AdminAlertsPage() {
  const [alerts, setAlerts] = useState<SystemAlert[]>([]);
  const [includeResolved, setIncludeResolved] = useState(false);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [actionError, setActionError] = useState('');
  const [resolving, setResolving] = useState<number | null>(null);
  const mounted = useRef(true);

  useEffect(() => () => { mounted.current = false; }, []);

  const load = useCallback(async (silent = false) => {
    if (!silent) setRefreshing(true);
    try {
      const res = await api.getSystemAlerts(includeResolved, 100);
      if (!mounted.current) return;
      setAlerts(Array.isArray(res) ? res : res?.items || []);
      setError('');
    } catch (err: any) {
      if (mounted.current) setError(err.message || 'Ошибка загрузки алертов');
    } finally {
      if (mounted.current) { setLoading(false); setRefreshing(false); }
    }
  }, [includeResolved]);

  useEffect(() => { setLoading(true); load(); }, [load]);

  // Алерты обновляем реже — это фоновый мониторинг
  useEffect(() => {
    const t = setInterval(() => load(true), 30000);
    return () => clearInterval(t);
  }, [load]);


  const renderVideoContext = (a: SystemAlert) => {
    if (!a.related_job_id && !a.related_publish_id) return null;
    
    return (
      <div className="mt-3 pt-3 border-t border-white/5 text-xs text-slate-400 flex gap-4">
        {a.related_job_id && (
          <a
            href={`/admin/video/${a.related_job_id}`}
            className="hover:text-blue-400 underline transition-colors font-medium"
          >
            → Видео-джоб #{a.related_job_id}
          </a>
        )}
        {a.related_publish_id && (
          <span className="text-slate-500">
            Публикация #{a.related_publish_id}
          </span>
        )}
      </div>
    );
  };

  const resolve = async (id: number) => {
    setResolving(id);
    setActionError('');
    try {
      await api.resolveSystemAlert(id);
      await load(true);
    } catch (err: any) {
      setActionError(err.message || 'Не удалось закрыть алерт');
    } finally {
      if (mounted.current) setResolving(null);
    }
  };

  if (loading && alerts.length === 0) return <LoadingSkeleton variant="dashboard" />;
  if (error && alerts.length === 0) return <ErrorState message={error} />;

  const open = alerts.filter((a) => !a.is_resolved);
  const critical = open.filter((a) => (a.severity || '').toLowerCase() === 'critical').length;
  const warning = open.filter((a) => (a.severity || '').toLowerCase() === 'warning').length;

  return (
    <div className="space-y-8 md:space-y-10 max-w-5xl mx-auto">
      <PageHeader title="Системные алерты" description="Квоты, токены и здоровье интеграций публикации.">
        <button
          onClick={() => load()}
          className="inline-flex items-center gap-2 px-5 py-3 min-h-[44px] rounded-xl text-xs font-black uppercase tracking-widest text-slate-300 border border-white/[0.08] hover:bg-white/[0.05] hover:text-white transition-colors"
        >
          <RefreshCw size={14} className={refreshing ? 'animate-spin' : ''} /> Обновить
        </button>
      </PageHeader>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 md:gap-6">
        <StatCard title="Открытых" value={open.length} icon={<Bell />} trend={open.length > 0 ? 'down' : 'up'} />
        <StatCard title="Critical" value={critical} icon={<ShieldAlert />} description="Требуют вмешательства." trend={critical > 0 ? 'down' : 'neutral'} />
        <StatCard title="Warning" value={warning} icon={<AlertTriangle />} trend={warning > 0 ? 'down' : 'neutral'} />
      </div>

      <label className="flex items-center gap-3 cursor-pointer select-none w-fit">
        <input
          type="checkbox"
          checked={includeResolved}
          onChange={(e) => setIncludeResolved(e.target.checked)}
          className="w-5 h-5 rounded-md bg-white/[0.05] border border-white/[0.1] accent-red-500"
        />
        <span className="text-sm text-slate-300 font-bold">Показывать закрытые</span>
      </label>

      {actionError && (
        <div className="text-sm text-red-400 font-bold bg-red-500/10 border border-red-500/20 rounded-xl px-4 py-3">{actionError}</div>
      )}

      {alerts.length === 0 ? (
        <EmptyState icon={<CheckCircle2 />} title="Алертов нет" description="Все интеграции работают в норме." />
      ) : (
        <div className="space-y-4">
          {alerts.map((a) => {
            const sev = severityMeta(a.severity);
            const cat = categoryMeta(a.category);
            const remediation = a.meta?.remediation as string | undefined;
            return (
              <div
                key={a.id}
                className={`glass p-5 md:p-6 rounded-[1.5rem] border ${a.is_resolved ? 'border-white/[0.05] opacity-60' : sev.card} transition-opacity`}
              >
                <div className="flex flex-wrap items-center gap-2 mb-3">
                  <span className={`inline-flex items-center px-3 py-1 rounded-full border text-[10px] font-black uppercase tracking-widest ${sev.badge}`}>
                    {sev.label}
                  </span>
                  <span className="inline-flex items-center gap-1.5 text-[10px] text-slate-400 font-black uppercase tracking-widest px-3 py-1 rounded-full border border-white/[0.08]">
                    {cat.icon} {cat.label}
                  </span>
                  {a.is_resolved && (
                    <span className="inline-flex items-center gap-1.5 text-[10px] text-emerald-400 font-black uppercase tracking-widest">
                      <CheckCircle2 size={12} /> закрыт {formatDate(a.resolved_at)}
                    </span>
                  )}
                  <span className="ml-auto text-[11px] text-slate-500 font-bold whitespace-nowrap">{formatDate(a.created_at)}</span>
                </div>

                <h3 className="text-base md:text-lg font-black text-white tracking-tight mb-1.5 break-words">{a.title}</h3>
                {a.message && <p className="text-sm text-slate-400 font-light break-words">{a.message}</p>}
                {renderVideoContext(a)}

                {remediation && (
                  <div className="mt-4 flex gap-2.5 text-sm text-slate-300 bg-white/[0.03] border border-white/[0.05] rounded-xl px-4 py-3">
                    <Wrench size={15} className="text-slate-500 shrink-0 mt-0.5" />
                    <span className="break-words">{remediation}</span>
                  </div>
                )}

                {!a.is_resolved && (
                  <div className="mt-4">
                    <button
                      onClick={() => resolve(a.id)}
                      disabled={resolving !== null}
                      className="inline-flex items-center gap-2 px-4 py-2.5 min-h-[40px] rounded-xl text-xs font-black uppercase tracking-widest text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 hover:bg-emerald-500/20 transition-colors disabled:opacity-40 disabled:pointer-events-none"
                    >
                      <CheckCircle2 size={14} className={resolving === a.id ? 'animate-spin' : ''} /> Закрыть
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
