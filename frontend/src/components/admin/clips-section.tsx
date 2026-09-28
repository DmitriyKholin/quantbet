'use client';

// Секция «Клипы» в админ-видеофабрике: выбор свежего/исторического матча →
// создание клипа → статусы → «Опубликовать» (через штатный /video/jobs/{id}/publish).
// Весь рич-публикации (IG/YT/оба, хэштеги) — тот же, что у остальных роликов.

import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';
import { Clapperboard, RefreshCw, Plus, X, Bot } from 'lucide-react';
import type { ClipsJob, ClipMatchOption, ClipMode } from '@/types/video';
import { StatusBadge, formatDate } from '@/components/admin/video-status';

const MODES: { key: ClipMode; label: string }[] = [
  { key: 'recent', label: 'Свежие' },
  { key: 'historical', label: 'Исторические' },
];

export function ClipsSection() {
  const [mode, setMode] = useState<ClipMode>('recent');
  const [matches, setMatches] = useState<ClipMatchOption[]>([]);
  const [jobs, setJobs] = useState<ClipsJob[]>([]);
  const [sel, setSel] = useState<number | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');
  const [pubBusy, setPubBusy] = useState<number | null>(null);
  const mounted = useRef(true);

  useEffect(() => { mounted.current = true; return () => { mounted.current = false; }; }, []);

  const load = useCallback(async () => {
    try {
      const [m, j] = await Promise.all([api.getClipMatches(mode), api.getClipsJobs(mode)]);
      if (!mounted.current) return;
      setMatches(m);
      setJobs(j.items);
      setSel((s) => (m.some((x) => x.match_id === s) ? s : (m[0]?.match_id ?? null)));
      setErr('');
    } catch (e: any) {
      if (mounted.current) setErr(e.message || 'Ошибка загрузки клипов');
    }
  }, [mode]);

  useEffect(() => { load(); }, [load]);

  const create = async () => {
    if (!sel) return;
    setBusy(true); setErr('');
    try {
      await api.createClipJob(sel, mode, ['instagram', 'youtube'], false);
      await load();
    } catch (e: any) { setErr(e.message || 'Не удалось создать клип'); }
    finally { setBusy(false); }
  };

  const publish = async (job: ClipsJob) => {
    if (!job.render_job_id) return;
    setPubBusy(job.id); setErr('');
    try {
      const plats = job.target_platforms?.length ? job.target_platforms : ['instagram', 'youtube'];
      await api.publishVideoJob(job.render_job_id, plats, 'now');
      await load();
    } catch (e: any) { setErr(e.message || 'Ошибка публикации'); }
    finally { setPubBusy(null); }
  };

  const retry = async (job: ClipsJob) => {
    try { await api.retryClipJob(job.id); await load(); }
    catch (e: any) { setErr(e.message || 'Ошибка ретрая'); }
  };

  return (
    <div className="glass rounded-2xl border border-white/[0.05] overflow-hidden">
      <div className="px-5 py-4 border-b border-white/[0.06] flex items-center gap-3">
        <div className="p-2.5 rounded-xl bg-red-500/10 text-red-400"><Clapperboard size={20} /></div>
        <div className="flex-1 min-w-0">
          <h2 className="text-sm font-black text-slate-100">Клипы матчей</h2>
          <p className="text-xs text-slate-500">Реальный футбол + наша аналитика поверх. Лого и CTA — как у всех роликов.</p>
        </div>
        <div className="flex items-center gap-1 rounded-xl border border-white/[0.06] p-1">
          {MODES.map((m) => (
            <button
              key={m.key}
              onClick={() => { setMode(m.key); }}
              className={`px-3 py-1.5 rounded-lg text-[11px] font-black uppercase tracking-wider transition-colors ${
                mode === m.key ? 'bg-red-500/20 text-red-300' : 'text-slate-400 hover:text-slate-100'
              }`}
            >{m.label}</button>
          ))}
        </div>
      </div>

      <div className="p-5 space-y-5">
        {/* Выбор матча */}
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={sel ?? ''}
            onChange={(e) => setSel(Number(e.target.value))}
            className="flex-1 min-w-[220px] bg-[#0b0b0f] border border-white/[0.06] rounded-xl px-3 py-2.5 text-sm font-bold text-slate-200 outline-none focus:border-red-500/40"
          >
            <option value="">— выбери матч —</option>
            {matches.map((m) => (
              <option key={m.match_id} value={m.match_id}>
                {m.home_team} {m.home_score ?? ''}–{m.away_score ?? ''} {m.away_team} · {m.league_name || m.league_code} · {formatDate(m.match_date)}
              </option>
            ))}
          </select>
          <button
            onClick={create}
            disabled={busy || !sel}
            className="px-4 py-2.5 rounded-xl bg-red-500 text-white text-xs font-black uppercase tracking-widest hover:bg-red-400 disabled:opacity-40 flex items-center gap-2"
          >
            {busy ? <RefreshCw size={14} className="animate-spin" /> : <Plus size={14} />}
            Создать клип
          </button>
        </div>

        {err && <div className="text-xs text-red-400 font-bold">{err}</div>}

        {/* Лента клипов */}
        {jobs.length === 0 ? (
          <p className="text-xs text-slate-500">Клипов нет. Выбери матч и нажми «Создать».</p>
        ) : (
          <div className="space-y-2">
            {jobs.map((job) => (
              <div key={job.id} className="flex items-center gap-3 rounded-xl border border-white/[0.05] p-3">
                <div className="w-10 h-14 rounded-lg bg-black/40 flex items-center justify-center overflow-hidden shrink-0">
                  {job.thumbnail_url ? (
                    <img src={job.thumbnail_url.startsWith('http') ? job.thumbnail_url : `/${job.thumbnail_url}`} alt="" className="w-full h-full object-cover" />
                  ) : (
                    <Clapperboard size={16} className="text-slate-700" />
                  )}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-bold text-slate-200 truncate">
                    {job.home_team} — {job.away_team}
                  </p>
                  <div className="flex items-center gap-2 mt-1 flex-wrap">
                    <StatusBadge status={job.status} />
                    <span className="text-[10px] text-slate-500 font-bold uppercase">{job.step || 'в очереди'}</span>
                    {job.status === 'running' && <span className="text-[10px] text-amber-300 font-bold">{job.progress}%</span>}
                    <span className="text-[10px] text-slate-600 font-bold">{formatDate(job.created_at)}</span>
                  </div>
                  {job.error_message && <p className="text-[10px] text-red-400 mt-1 truncate">{job.error_message}</p>}
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  {job.status === 'failed' && (
                    <button onClick={() => retry(job)} className="p-2 rounded-lg text-slate-300 hover:text-white border border-white/[0.06] hover:bg-white/[0.03]" title="Ретрай">
                      <RefreshCw size={14} />
                    </button>
                  )}
                  {job.render_job_id && job.status === 'done' && (
                    <button
                      onClick={() => publish(job)}
                      disabled={pubBusy === job.id}
                      className="px-3 py-2 rounded-lg bg-red-500/20 border border-red-500/40 text-red-300 text-[10px] font-black uppercase tracking-wider hover:bg-red-500/30 disabled:opacity-40 flex items-center gap-1.5"
                    >
                      {pubBusy === job.id ? <RefreshCw size={12} className="animate-spin" /> : <Bot size={12} />}
                      Опубликовать
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
