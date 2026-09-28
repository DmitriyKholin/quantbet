'use client';

// Автопилот: три слота публикации в сутки. Cron-строк в интерфейсе нет
// намеренно — время задаётся как обычные часы, таймзона фиксирована МСК.

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import {
  ArrowLeft, Bot, Instagram, Youtube, AlertTriangle, Check, X, Clock, Film,
} from 'lucide-react';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { PlatformBadges, stageLabel } from '@/components/admin/video-status';
import type { AutopilotState, AutopilotSlot, AutopilotToday, Platform } from '@/types/video';

export default function AutopilotPage() {
  const [state, setState] = useState<AutopilotState | null>(null);
  const [today, setToday] = useState<AutopilotToday | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState('');
  const mounted = useRef(true);

  useEffect(() => () => { mounted.current = false; }, []);

  const load = useCallback(async (silent = false) => {
    try {
      const [s, t] = await Promise.all([api.getAutopilot(), api.getAutopilotToday().catch(() => null)]);
      if (!mounted.current) return;
      setState(s); setToday(t); setError('');
    } catch (e: any) {
      if (mounted.current && !silent) setError(e.message || 'Ошибка загрузки');
    } finally { if (mounted.current) setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const t = setInterval(() => load(true), 15000);
    return () => clearInterval(t);
  }, [load]);

  const toggleAll = async () => {
    if (!state) return;
    const next = !state.enabled;
    if (next && !confirm(
      'Включить автопилот?\n\nРолики будут создаваться и публиковаться в соцсети АВТОМАТИЧЕСКИ, без вашего просмотра.'
    )) return;
    setBusy('toggle');
    try { setState(await api.toggleAutopilot(next)); await load(); }
    catch (e: any) { setError(e.message || 'Ошибка'); }
    finally { setBusy(''); }
  };

  const patchSlot = async (slot: AutopilotSlot, data: any) => {
    setBusy(`s${slot.id}`);
    try { await api.updateAutopilotSlot(slot.id, data); await load(); }
    catch (e: any) { setError(e.message || 'Ошибка'); }
    finally { setBusy(''); }
  };

  if (loading && !state) return <LoadingSkeleton variant="dashboard" />;
  if (error && !state) return <ErrorState message={error} />;

  return (
    <div className="space-y-6 max-w-5xl mx-auto">
      <Link href="/admin/video" className="inline-flex items-center gap-2 text-xs font-bold text-slate-400 hover:text-white">
        <ArrowLeft size={14} /> К видео-фабрике
      </Link>

      {/* Главный рубильник */}
      <div className="glass rounded-2xl border border-white/[0.05] p-6">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div className="flex items-start gap-4">
            <div className={`p-3 rounded-xl ${state?.enabled ? 'bg-emerald-500/10 text-emerald-400' : 'bg-white/[0.03] text-slate-500'}`}>
              <Bot size={22} />
            </div>
            <div>
              <h1 className="text-xl font-black text-white">Автопилот</h1>
              <p className="text-xs text-slate-500 mt-1 max-w-md leading-relaxed">
                Ролики создаются и публикуются автоматически, без подтверждения.
                В течение дня тематика и стиль не повторяются.
              </p>
            </div>
          </div>
          <button onClick={toggleAll} disabled={busy === 'toggle'}
            className={`relative w-16 h-9 rounded-full transition-colors shrink-0 ${
              state?.enabled ? 'bg-emerald-500' : 'bg-white/[0.1]'}`}>
            <span className={`absolute top-1 w-7 h-7 rounded-full bg-white transition-all ${
              state?.enabled ? 'left-8' : 'left-1'}`} />
          </button>
        </div>

        {state?.dry_run && (
          <div className="mt-4 px-4 py-3 rounded-xl bg-amber-500/10 border border-amber-500/30 flex gap-2.5">
            <AlertTriangle size={15} className="text-amber-400 shrink-0 mt-0.5" />
            <p className="text-[11px] text-amber-200 leading-relaxed">
              <b>Тест-режим.</b> Ролики собираются полностью, но в соцсети не уходят.
              Для реальной публикации выключите <code className="text-amber-300">PUBLISH_DRY_RUN</code> в настройках сервера.
            </p>
          </div>
        )}
      </div>

      {/* Слоты */}
      <div>
        <h2 className="text-[11px] font-black uppercase tracking-widest text-slate-500 mb-3">
          Расписание · время московское
        </h2>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {(state?.slots || []).map((slot) => (
            <div key={slot.id} className={`glass rounded-2xl border p-5 space-y-4 transition-colors ${
              slot.enabled ? 'border-emerald-500/20' : 'border-white/[0.05]'}`}>
              <div className="flex items-center justify-between">
                <input
                  type="time" defaultValue={slot.slot_time}
                  onBlur={(e) => e.target.value !== slot.slot_time && patchSlot(slot, { slot_time: e.target.value })}
                  className="bg-transparent text-2xl font-black text-white outline-none w-28 [color-scheme:dark]"
                />
                <button onClick={() => patchSlot(slot, { enabled: !slot.enabled })} disabled={busy === `s${slot.id}`}
                  className={`relative w-11 h-6 rounded-full transition-colors ${
                    slot.enabled ? 'bg-emerald-500' : 'bg-white/[0.1]'}`}>
                  <span className={`absolute top-0.5 w-5 h-5 rounded-full bg-white transition-all ${
                    slot.enabled ? 'left-5.5' : 'left-0.5'}`} />
                </button>
              </div>

              <div className="space-y-1.5">
                {(['instagram', 'youtube'] as Platform[]).map((p) => {
                  const on = slot.platforms.includes(p);
                  const Icon = p === 'instagram' ? Instagram : Youtube;
                  return (
                    <button key={p}
                      onClick={() => {
                        const next = on ? slot.platforms.filter((x) => x !== p) : [...slot.platforms, p];
                        if (next.length) patchSlot(slot, { platforms: next });
                      }}
                      className={`w-full px-3 py-2 rounded-lg border flex items-center gap-2 text-[11px] font-bold transition-all ${
                        on ? 'border-white/[0.12] bg-white/[0.05] text-white'
                           : 'border-white/[0.05] text-slate-600'}`}>
                      <Icon size={13} />
                      {p === 'instagram' ? 'Instagram' : 'YouTube'}
                      {on && <Check size={12} className="ml-auto text-emerald-400" />}
                    </button>
                  );
                })}
              </div>

              <div className="flex items-center gap-2 text-[10px] text-slate-600 font-bold">
                <Clock size={11} />
                <span>рендер за</span>
                <input type="number" min={15} max={600} step={15} defaultValue={slot.lead_time_min}
                  onBlur={(e) => {
                    const v = Number(e.target.value);
                    if (v !== slot.lead_time_min && v >= 15) patchSlot(slot, { lead_time_min: v });
                  }}
                  className="w-12 bg-white/[0.03] border border-white/[0.06] rounded px-1.5 py-0.5 text-slate-300 outline-none" />
                <span>мин</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Что было за сутки */}
      <div>
        <h2 className="text-[11px] font-black uppercase tracking-widest text-slate-500 mb-3">За последние сутки</h2>
        {!today?.jobs?.length ? (
          <div className="glass rounded-2xl border border-white/[0.05] p-8 text-center">
            <Film size={24} className="text-slate-700 mx-auto mb-2" />
            <p className="text-xs text-slate-500 font-bold">Автопилот пока не создавал роликов</p>
          </div>
        ) : (
          <div className="glass rounded-2xl border border-white/[0.05] divide-y divide-white/[0.04]">
            {today.jobs.map((j) => (
              <Link key={j.id} href={`/admin/video/${j.id}`}
                className="flex items-center gap-3 px-4 py-3 hover:bg-white/[0.02] transition-colors">
                <span className={`w-2 h-2 rounded-full shrink-0 ${
                  j.status === 'done' ? 'bg-emerald-400'
                  : j.status === 'failed' ? 'bg-red-400' : 'bg-amber-400 animate-pulse'}`} />
                <span className="text-xs font-bold text-slate-300 w-14 shrink-0">
                  {(state?.slots.find((s) => String(s.id) === j.slot)?.slot_time) || '—'}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-xs text-slate-200 font-bold truncate">{j.topic || j.format_title}</span>
                  <span className="block text-[10px] text-slate-600">
                    {j.format_title} · {j.style_title} · {stageLabel(j.status)}
                    {j.status !== 'done' && j.status !== 'failed' ? ` ${j.progress}%` : ''}
                  </span>
                </span>
                <PlatformBadges state={j.publish_state} />
              </Link>
            ))}
          </div>
        )}
      </div>

      {error && (
        <div className="px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30 flex items-center gap-2">
          <X size={14} className="text-red-400" />
          <p className="text-[11px] text-red-300 font-bold">{error}</p>
        </div>
      )}
    </div>
  );
}
