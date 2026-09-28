'use client';

// Главный экран видео-фабрики.
// Принцип: 2 клика до ролика. Форма создания — выезжающая панель с ДВУМЯ
// выборами (тематика и стиль), оба допускают «Случайно». Всё техническое
// (тема, скрипт, голос, музыка, хук, длительность) подбирает бэкенд.

import { useCallback, useEffect, useRef, useState } from 'react';
import Link from 'next/link';
import { api } from '@/lib/api';
import { Film, Plus, RefreshCw, X, Sparkles, Bot, AlertTriangle, Clock } from 'lucide-react';
import { ClipsSectionV2 } from '@/components/admin/clips-section-v2';
import { PageHeader } from '@/components/ui/page-header';
import { LoadingSkeleton } from '@/components/ui/loading-skeleton';
import { ErrorState } from '@/components/ui/error-state';
import { EmptyState } from '@/components/ui/empty-state';
import { Button } from '@/components/ui/button';
import {
  StatusBadge, PlatformBadges, StylePill, formatDate, mediaSrc, isActive, stageLabel,
} from '@/components/admin/video-status';
import type {
  VideoRenderJobList, VideoRenderJobListItem, VideoCatalog, StyleOption, AutopilotState,
} from '@/types/video';

const FILTERS = [
  { key: 'all', label: 'Все' },
  { key: 'active', label: 'В работе' },
  { key: 'ready', label: 'Готовы' },
  { key: 'published', label: 'Опубликованы' },
  { key: 'failed', label: 'Ошибки' },
];
const PAGE_SIZE = 24;

export default function AdminVideoPage() {
  const [data, setData] = useState<VideoRenderJobList | null>(null);
  const [catalog, setCatalog] = useState<VideoCatalog | null>(null);
  const [autopilot, setAutopilot] = useState<AutopilotState | null>(null);
  const [filter, setFilter] = useState('all');
  const [offset, setOffset] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [drawer, setDrawer] = useState(false);
  const mounted = useRef(true);

  useEffect(() => () => { mounted.current = false; }, []);

  const load = useCallback(async (silent = false) => {
    try {
      const res = await api.getVideoJobs(filter, PAGE_SIZE, offset);
      if (mounted.current) { setData(res); setError(''); }
    } catch (e: any) {
      if (mounted.current && !silent) setError(e.message || 'Ошибка загрузки');
    } finally {
      if (mounted.current) setLoading(false);
    }
  }, [filter, offset]);

  useEffect(() => { setLoading(true); load(); }, [load]);

  useEffect(() => {
    Promise.all([api.getVideoCatalog(), api.getAutopilot()])
      .then(([c, a]) => { if (mounted.current) { setCatalog(c); setAutopilot(a); } })
      .catch(() => {});
  }, []);

  // Опрашиваем только пока что-то рендерится: постоянный поллинг ленты
  // без нужды греет и браузер, и API.
  useEffect(() => {
    const active = (data?.items || []).some((j) => isActive(j.status));
    if (!active) return;
    const t = setInterval(() => load(true), 3000);
    return () => clearInterval(t);
  }, [data, load]);

  const items = data?.items || [];
  const styleMap = new Map<string, StyleOption>((catalog?.styles || []).map((s) => [s.key, s]));

  if (loading && !data) return <LoadingSkeleton variant="dashboard" />;
  if (error && !data) return <ErrorState message={error} />;

  return (
    <div className="space-y-6 max-w-7xl mx-auto">
      <PageHeader title="Видео-фабрика" description="Ролики для Instagram Reels и YouTube Shorts.">
        <Button onClick={() => setDrawer(true)} icon={<Plus size={18} />}>Создать ролик</Button>
      </PageHeader>

      {/* Статус автопилота — видно сразу, без перехода на отдельную страницу */}
      <Link href="/admin/video/autopilot" className="block">
        <div className="glass rounded-2xl border border-white/[0.05] p-4 flex items-center gap-4 hover:bg-white/[0.02] transition-colors">
          <div className={`p-2.5 rounded-xl ${autopilot?.enabled ? 'bg-emerald-500/10 text-emerald-400' : 'bg-white/[0.03] text-slate-500'}`}>
            <Bot size={20} />
          </div>
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="text-sm font-black text-slate-100">
                Автопилот {autopilot?.enabled ? 'включён' : 'выключен'}
              </span>
              {autopilot?.enabled && (
                <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              )}
              {autopilot?.dry_run && (
                <span className="px-2 py-0.5 rounded-md bg-amber-500/10 border border-amber-500/30 text-amber-300 text-[10px] font-bold">
                  ТЕСТ-РЕЖИМ
                </span>
              )}
            </div>
            <p className="text-xs text-slate-500 mt-0.5">
              {autopilot?.slots?.length
                ? `Слоты: ${autopilot.slots.map((s) => s.slot_time).join(' · ')} МСК`
                : 'Настроить расписание публикаций'}
            </p>
          </div>
          <span className="text-xs text-slate-500 font-bold shrink-0">Настроить →</span>
        </div>
      </Link>

      <ClipsSectionV2 />

      <div className="flex flex-wrap items-center gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => { setFilter(f.key); setOffset(0); }}
            className={`px-4 py-2 rounded-xl text-xs font-black uppercase tracking-widest border transition-colors ${
              filter === f.key
                ? 'text-white bg-white/[0.06] border-red-500/40'
                : 'text-slate-400 border-white/[0.05] hover:text-slate-100 hover:bg-white/[0.03]'
            }`}
          >{f.label}</button>
        ))}
        <button onClick={() => load()} className="ml-auto p-2.5 rounded-xl text-slate-400 hover:text-white border border-white/[0.05] hover:bg-white/[0.03]">
          <RefreshCw size={16} />
        </button>
      </div>

      {error && <div className="text-xs text-red-400 font-bold">{error}</div>}

      {items.length === 0 ? (
        <EmptyState icon={<Film />} title="Роликов нет" description="Нажмите «Создать ролик» — выберите тематику и стиль, остальное сделает система." />
      ) : (
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5 gap-4">
          {items.map((job) => (
            <JobCard key={job.id} job={job} style={styleMap.get(job.style || '')} />
          ))}
        </div>
      )}

      {(data?.total ?? 0) > PAGE_SIZE && (
        <div className="flex items-center justify-between">
          <Button variant="ghost" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}>Назад</Button>
          <span className="text-xs text-slate-500 font-bold">
            {offset + 1}–{Math.min(offset + PAGE_SIZE, data?.total ?? 0)} из {data?.total}
          </span>
          <Button variant="ghost" disabled={offset + PAGE_SIZE >= (data?.total ?? 0)} onClick={() => setOffset(offset + PAGE_SIZE)}>Вперёд</Button>
        </div>
      )}

      {drawer && (
        <CreateDrawer
          catalog={catalog}
          onClose={() => setDrawer(false)}
          onCreated={() => { setDrawer(false); setFilter('all'); setOffset(0); load(); }}
        />
      )}
    </div>
  );
}

function JobCard({ job, style }: { job: VideoRenderJobListItem; style?: StyleOption }) {
  const active = isActive(job.status);
  const failed = job.status === 'failed';
  return (
    <Link href={`/admin/video/${job.id}`} className="group block">
      <div className="glass rounded-2xl border border-white/[0.05] overflow-hidden hover:border-white/[0.12] transition-all">
        {/* 9:16 — вертикаль как на площадках */}
        <div className="relative aspect-[9/16] bg-black/40">
          {job.thumbnail_url ? (
            <img src={mediaSrc(job.thumbnail_url)} alt="" className="w-full h-full object-cover" />
          ) : (
            <div className="w-full h-full flex items-center justify-center"
                 style={{ background: style ? `linear-gradient(160deg, ${style.bg}, ${style.accent}22)` : undefined }}>
              {failed ? <AlertTriangle size={28} className="text-red-500/60" />
                      : <Film size={28} className="text-slate-700" />}
            </div>
          )}
          {active && (
            <div className="absolute inset-x-0 bottom-0 bg-black/80 backdrop-blur-sm px-2.5 py-2">
              <div className="flex items-center justify-between text-[10px] font-bold text-amber-300 mb-1">
                <span>{stageLabel(job.status)}</span><span>{job.progress}%</span>
              </div>
              <div className="h-1 bg-white/10 rounded-full overflow-hidden">
                <div className="h-full bg-amber-400 transition-all duration-700" style={{ width: `${job.progress}%` }} />
              </div>
            </div>
          )}
          {job.source_ref?.startsWith('autopilot') && (
            <span className="absolute top-2 left-2 p-1.5 rounded-lg bg-black/70 text-emerald-400" title="Создан автопилотом">
              <Bot size={12} />
            </span>
          )}
        </div>
        <div className="p-3 space-y-2">
          <p className="text-xs font-bold text-slate-200 line-clamp-2 leading-snug min-h-[2rem] group-hover:text-white">
            {job.topic || job.format_title || 'Без названия'}
          </p>
          <div className="flex items-center gap-1.5 flex-wrap">
            <span className="text-[10px] text-slate-500 font-bold uppercase">{job.format_title}</span>
            <StylePill title={job.style_title} bg={style?.bg} accent={style?.accent} />
          </div>
          <div className="flex items-center justify-between gap-2">
            {job.status === 'done' ? <PlatformBadges state={job.publish_state} /> : <StatusBadge status={job.status} />}
            <span className="text-[10px] text-slate-600 font-bold shrink-0">{formatDate(job.created_at)}</span>
          </div>
        </div>
      </div>
    </Link>
  );
}

// Панель создания. Всего два выбора — намеренно: любое дополнительное поле
// здесь означает, что пользователь должен знать внутренности пайплайна.
function CreateDrawer({ catalog, onClose, onCreated }:
  { catalog: VideoCatalog | null; onClose: () => void; onCreated: () => void }) {
  const [format, setFormat] = useState<string | null>(null);
  const [style, setStyle] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState('');

  const create = async () => {
    setBusy(true); setErr('');
    try {
      await api.createVideoJob(format, style);
      onCreated();
    } catch (e: any) {
      setErr(e.message || 'Не удалось создать ролик');
    } finally { setBusy(false); }
  };

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <div className="absolute inset-0 bg-black/70 backdrop-blur-sm" onClick={onClose} />
      <div className="relative w-full max-w-lg h-full bg-[#0b0b0f] border-l border-white/[0.08] overflow-y-auto">
        <div className="sticky top-0 bg-[#0b0b0f]/95 backdrop-blur border-b border-white/[0.06] px-6 py-4 flex items-center justify-between z-10">
          <h2 className="text-lg font-black text-white">Новый ролик</h2>
          <button onClick={onClose} className="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.05]">
            <X size={18} />
          </button>
        </div>

        <div className="p-6 space-y-7">
          <section>
            <h3 className="text-[11px] font-black uppercase tracking-widest text-slate-500 mb-3">Тематика</h3>
            <div className="space-y-2">
              <ChoiceRow
                active={format === null}
                onClick={() => setFormat(null)}
                icon={<Sparkles size={16} className="text-amber-400" />}
                title="Случайно"
                desc="Система выберет тематику, для которой есть свежие данные"
              />
              {(catalog?.formats || []).map((f) => (
                <ChoiceRow
                  key={f.key}
                  active={format === f.key}
                  onClick={() => setFormat(f.key)}
                  title={f.title}
                  desc={f.description}
                  badge={f.uses_db_numbers ? 'наши цифры' : undefined}
                  meta={`~${f.target_duration_sec} сек`}
                />
              ))}
            </div>
          </section>

          <section>
            <h3 className="text-[11px] font-black uppercase tracking-widest text-slate-500 mb-3">Стиль</h3>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => setStyle(null)}
                className={`p-3 rounded-xl border text-left transition-all ${
                  style === null ? 'border-red-500/50 bg-white/[0.05]' : 'border-white/[0.06] hover:bg-white/[0.03]'}`}
              >
                <div className="h-10 rounded-lg mb-2 flex items-center justify-center bg-gradient-to-br from-slate-700 to-slate-900">
                  <Sparkles size={16} className="text-amber-400" />
                </div>
                <span className="text-xs font-bold text-slate-200">Случайно</span>
              </button>
              {(catalog?.styles || []).map((s) => (
                <button
                  key={s.key}
                  onClick={() => setStyle(s.key)}
                  className={`p-3 rounded-xl border text-left transition-all ${
                    style === s.key ? 'border-red-500/50 bg-white/[0.05]' : 'border-white/[0.06] hover:bg-white/[0.03]'}`}
                >
                  {/* Превью из РЕАЛЬНОЙ палитры бэка — видно, как выйдет ролик */}
                  <div className="h-10 rounded-lg mb-2 flex items-center justify-center gap-1.5"
                       style={{ background: `linear-gradient(135deg, ${s.bg}, ${s.accent}44)` }}>
                    <span className="w-4 h-4 rounded-full" style={{ background: s.primary }} />
                    <span className="w-4 h-4 rounded-full" style={{ background: s.accent }} />
                  </div>
                  <span className="text-xs font-bold text-slate-200">{s.title}</span>
                </button>
              ))}
            </div>
          </section>

          <p className="text-[11px] text-slate-500 leading-relaxed flex gap-2">
            <Clock size={13} className="shrink-0 mt-0.5" />
            Тема, текст, озвучка, музыка и субтитры подбираются автоматически.
            Сборка занимает несколько минут — прогресс виден в ленте.
          </p>

          {err && (
            <div className="px-4 py-3 rounded-xl bg-red-500/10 border border-red-500/30 text-xs text-red-300 font-bold">
              {err}
            </div>
          )}

          <Button onClick={create} disabled={busy} icon={busy ? <RefreshCw size={18} className="animate-spin" /> : <Plus size={18} />}>
            {busy ? 'Создаём…' : 'Создать ролик'}
          </Button>
        </div>
      </div>
    </div>
  );
}

function ChoiceRow({ active, onClick, title, desc, icon, badge, meta }: {
  active: boolean; onClick: () => void; title: string; desc: string;
  icon?: React.ReactNode; badge?: string; meta?: string;
}) {
  return (
    <button onClick={onClick}
      className={`w-full p-3 rounded-xl border text-left transition-all flex gap-3 ${
        active ? 'border-red-500/50 bg-white/[0.05]' : 'border-white/[0.06] hover:bg-white/[0.03]'}`}>
      {icon && <span className="mt-0.5 shrink-0">{icon}</span>}
      <span className="min-w-0 flex-1">
        <span className="flex items-center gap-2 flex-wrap">
          <span className="text-sm font-bold text-slate-100">{title}</span>
          {badge && <span className="px-1.5 py-0.5 rounded bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-[9px] font-black uppercase">{badge}</span>}
          {meta && <span className="text-[10px] text-slate-600 font-bold">{meta}</span>}
        </span>
        <span className="block text-[11px] text-slate-500 mt-0.5 leading-snug">{desc}</span>
      </span>
    </button>
  );
}
