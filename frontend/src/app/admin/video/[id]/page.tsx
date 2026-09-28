'use client';

// Карточка ролика: посмотреть -> выбрать площадки -> опубликовать.
// Отдельной кнопки «Одобрить» здесь нет намеренно: нажатие «Опубликовать»
// И ЕСТЬ одобрение, бэкенд проставляет review_status сам. Два шага там,
// где человек делает одно решение, только замедляют работу.

import { useCallback, useEffect, useRef, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import { api } from '@/lib/api';
import {
  ArrowLeft, Instagram, Youtube, Send, Trash2, RefreshCw, AlertTriangle,
  ChevronDown, ExternalLink, Check, Film,
} from 'lucide-react';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { Button } from '@/components/ui/button';
import {
  StatusBadge, formatDate, mediaSrc, isActive, stageLabel,
} from '@/components/admin/video-status';
import type { VideoRenderJob, VideoPublishJob, Platform } from '@/types/video';

export default function VideoJobPage() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const jobId = Number(id);

  const [job, setJob] = useState<VideoRenderJob | null>(null);
  const [pubs, setPubs] = useState<VideoPublishJob[]>([]);
  const [script, setScript] = useState<any>(null);
  const [platforms, setPlatforms] = useState<Platform[]>(['instagram', 'youtube']);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const [msg, setMsg] = useState('');
  const [showScript, setShowScript] = useState(false);
  const mounted = useRef(true);

  useEffect(() => () => { mounted.current = false; }, []);

  const load = useCallback(async (silent = false) => {
    try {
      const [j, p] = await Promise.all([
        api.getVideoJob(jobId),
        api.getVideoPublishJobs(jobId).catch(() => []),
      ]);
      if (!mounted.current) return;
      setJob(j); setPubs(p || []); setError('');
      if (j.target_platforms?.length) setPlatforms(j.target_platforms);
    } catch (e: any) {
      if (mounted.current && !silent) setError(e.message || 'Ошибка загрузки');
    } finally { if (mounted.current) setLoading(false); }
  }, [jobId]);

  useEffect(() => { load(); }, [load]);

  useEffect(() => {
    api.getVideoJobScript(jobId).then((s) => mounted.current && setScript(s)).catch(() => {});
  }, [jobId]);

  // Пока рендер идёт или публикация в очереди — обновляем состояние.
  useEffect(() => {
    const busyNow = (job && isActive(job.status)) ||
      pubs.some((p) => p.status === 'pending' || p.status === 'publishing');
    if (!busyNow) return;
    const t = setInterval(() => load(true), 3000);
    return () => clearInterval(t);
  }, [job, pubs, load]);

  const togglePlatform = (p: Platform) =>
    setPlatforms((prev) => prev.includes(p) ? prev.filter((x) => x !== p) : [...prev, p]);

  const publish = async () => {
    if (!platforms.length) return;
    setBusy('publish'); setError(''); setMsg('');
    try {
      const r = await api.publishVideoJob(jobId, platforms, 'now');
      setMsg(r?.dry_run_mode
        ? 'Тест-режим: публикация имитирована, пост в соцсети не ушёл'
        : 'Отправлено в публикацию');
      await load();
    } catch (e: any) { setError(e.message || 'Ошибка публикации'); }
    finally { setBusy(''); }
  };

  const retryRender = async () => {
    setBusy('retry'); setError('');
    try { await api.retryVideoJob(jobId); await load(); }
    catch (e: any) { setError(e.message || 'Ошибка'); }
    finally { setBusy(''); }
  };

  const remove = async () => {
    if (!confirm('Удалить ролик и его файлы? Действие необратимо.')) return;
    setBusy('delete'); setError('');
    try { await api.deleteVideoJob(jobId); router.push('/admin/video'); }
    catch (e: any) { setError(e.message || 'Ошибка удаления'); setBusy(''); }
  };

  const retryPub = async (pid: number) => {
    setBusy(`pub${pid}`); setError('');
    try { await api.retryVideoPublishJob(pid); await load(); }
    catch (e: any) { setError(e.message || 'Ошибка'); }
    finally { setBusy(''); }
  };

  if (loading && !job) return <LoadingSkeleton variant="dashboard" />;
  if (error && !job) return <ErrorState message={error} />;
  if (!job) return null;

  const ready = job.status === 'done' && !!job.media_url;
  const published = pubs.filter((p) => p.status === 'done').map((p) => p.platform);

  return (
    <div className="space-y-6 max-w-6xl mx-auto">
      <Link href="/admin/video" className="inline-flex items-center gap-2 text-xs font-bold text-slate-400 hover:text-white">
        <ArrowLeft size={14} /> К списку роликов
      </Link>

      <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,340px)_1fr] gap-6">
        {/* Плеер */}
        <div className="space-y-3">
          <div className="glass rounded-2xl border border-white/[0.05] overflow-hidden bg-black">
            {ready ? (
              <video
                src={mediaSrc(job.media_url)}
                poster={mediaSrc(job.thumbnail_url)}
                controls playsInline
                className="w-full aspect-[9/16] object-contain bg-black"
              />
            ) : (
              <div className="w-full aspect-[9/16] flex flex-col items-center justify-center gap-3 p-6 text-center">
                {job.status === 'failed' ? (
                  <>
                    <AlertTriangle size={32} className="text-red-500/70" />
                    <p className="text-xs text-red-300 font-bold">Сборка не удалась</p>
                  </>
                ) : (
                  <>
                    <Film size={32} className="text-slate-700 animate-pulse" />
                    <p className="text-xs text-slate-400 font-bold">{stageLabel(job.status)}</p>
                    <div className="w-32 h-1 bg-white/10 rounded-full overflow-hidden">
                      <div className="h-full bg-amber-400 transition-all duration-700" style={{ width: `${job.progress}%` }} />
                    </div>
                  </>
                )}
              </div>
            )}
          </div>
          {ready && (
            <a href={mediaSrc(job.media_url)} target="_blank" rel="noreferrer"
               className="flex items-center justify-center gap-2 text-[11px] font-bold text-slate-500 hover:text-slate-300">
              <ExternalLink size={12} /> Открыть файл
            </a>
          )}
        </div>

        {/* Правая колонка */}
        <div className="space-y-5">
          <div>
            <h1 className="text-xl font-black text-white leading-tight">{job.topic || job.format_title}</h1>
            <div className="flex items-center gap-2 flex-wrap mt-2 text-[11px] text-slate-500 font-bold">
              <span className="uppercase">{job.format_title}</span><span>·</span>
              <span>{job.style_title}</span><span>·</span>
              <span>{formatDate(job.created_at)}</span>
              {job.source_ref?.startsWith('autopilot') && (
                <><span>·</span><span className="text-emerald-400">автопилот</span></>
              )}
            </div>
            <div className="mt-3"><StatusBadge status={job.status} /></div>
          </div>

          {job.error_message && (
            <div className="px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30">
              <p className="text-[11px] text-red-300 font-bold break-words">{job.error_message}</p>
            </div>
          )}

          {/* Публикация */}
          {ready && (
            <div className="glass rounded-2xl border border-white/[0.05] p-5 space-y-4">
              <h2 className="text-[11px] font-black uppercase tracking-widest text-slate-500">Публикация</h2>
              <div className="grid grid-cols-2 gap-2">
                {(['instagram', 'youtube'] as Platform[]).map((p) => {
                  const done = published.includes(p);
                  const on = platforms.includes(p);
                  const Icon = p === 'instagram' ? Instagram : Youtube;
                  return (
                    <button key={p} onClick={() => !done && togglePlatform(p)} disabled={done}
                      className={`p-3 rounded-xl border flex items-center gap-2.5 transition-all ${
                        done ? 'border-emerald-500/30 bg-emerald-500/10 cursor-default'
                             : on ? 'border-red-500/50 bg-white/[0.05]'
                                  : 'border-white/[0.06] hover:bg-white/[0.03]'}`}>
                      <Icon size={16} className={done ? 'text-emerald-400' : on ? 'text-white' : 'text-slate-500'} />
                      <span className={`text-xs font-bold ${done ? 'text-emerald-300' : on ? 'text-white' : 'text-slate-500'}`}>
                        {p === 'instagram' ? 'Instagram' : 'YouTube'}
                      </span>
                      {done && <Check size={13} className="text-emerald-400 ml-auto" />}
                    </button>
                  );
                })}
              </div>

              {msg && <p className="text-[11px] text-emerald-300 font-bold">{msg}</p>}
              {error && <p className="text-[11px] text-red-300 font-bold">{error}</p>}

              <Button onClick={publish} disabled={!platforms.length || busy === 'publish'}
                icon={busy === 'publish' ? <RefreshCw size={16} className="animate-spin" /> : <Send size={16} />}>
                {busy === 'publish' ? 'Отправляем…' : 'Опубликовать'}
              </Button>

              {pubs.length > 0 && (
                <div className="space-y-2 pt-1">
                  {pubs.map((p) => (
                    <div key={p.id} className="flex items-center gap-2 text-[11px] px-3 py-2 rounded-lg bg-white/[0.02] border border-white/[0.05]">
                      <span className="font-bold text-slate-300 w-20 shrink-0">
                        {p.platform === 'instagram' ? 'Instagram' : 'YouTube'}
                      </span>
                      <span className={`font-bold ${
                        p.status === 'done' ? 'text-emerald-400'
                        : p.status === 'failed' ? 'text-red-400' : 'text-amber-400'}`}>
                        {p.status === 'done' ? 'опубликовано'
                         : p.status === 'failed' ? 'ошибка' : 'в очереди'}
                      </span>
                      {p.dry_run && <span className="text-slate-600">(тест)</span>}
                      {p.external_url && !p.external_url.startsWith('dryrun') && (
                        <a href={p.external_url} target="_blank" rel="noreferrer" className="text-slate-400 hover:text-white">
                          <ExternalLink size={12} />
                        </a>
                      )}
                      {p.status === 'failed' && (
                        <button onClick={() => retryPub(p.id)} disabled={busy === `pub${p.id}`}
                          className="ml-auto px-2 py-1 rounded-md bg-white/[0.05] hover:bg-white/[0.1] font-bold text-slate-300">
                          Повторить
                        </button>
                      )}
                      {p.error_message && (
                        <span className="w-full text-[10px] text-red-400/80 break-words">{p.error_message}</span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Сценарий */}
          {script && (
            <div className="glass rounded-2xl border border-white/[0.05] overflow-hidden">
              <button onClick={() => setShowScript(!showScript)}
                className="w-full px-5 py-4 flex items-center justify-between hover:bg-white/[0.02]">
                <span className="text-[11px] font-black uppercase tracking-widest text-slate-500">Текст ролика</span>
                <ChevronDown size={16} className={`text-slate-500 transition-transform ${showScript ? 'rotate-180' : ''}`} />
              </button>
              {showScript && (
                <div className="px-5 pb-5 space-y-3">
                  {(script.scenes || []).map((sc: any, i: number) => (
                    <div key={i} className="pl-3 border-l-2 border-white/[0.08]">
                      <p className="text-[10px] font-black uppercase text-slate-600">{sc.role}</p>
                      <p className="text-xs text-slate-300 mt-1 leading-relaxed">{sc.narration}</p>
                      {sc.on_screen && <p className="text-[10px] text-slate-500 mt-1">На экране: {sc.on_screen}</p>}
                    </div>
                  ))}
                  {script.source?.items?.[0]?.link && (
                    <a href={script.source.items[0].link} target="_blank" rel="noreferrer"
                       className="inline-flex items-center gap-1.5 text-[10px] text-slate-500 hover:text-slate-300 font-bold pt-1">
                      <ExternalLink size={11} /> Источник новости
                    </a>
                  )}
                </div>
              )}
            </div>
          )}

          <div className="flex gap-2 flex-wrap">
            {(job.status === 'failed' || job.status === 'done') && (
              <Button variant="ghost" onClick={retryRender} disabled={busy === 'retry'}
                icon={<RefreshCw size={15} className={busy === 'retry' ? 'animate-spin' : ''} />}>
                Пересобрать
              </Button>
            )}
            {published.length === 0 && (
              <Button variant="ghost" onClick={remove} disabled={busy === 'delete'} icon={<Trash2 size={15} />}>
                Удалить
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
