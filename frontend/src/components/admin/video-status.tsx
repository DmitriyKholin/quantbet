'use client';

// Общие элементы видео-админки: статусы, платформы, форматирование.
// Вынесено сюда, чтобы лента, карточка ролика и автопилот показывали
// одно и то же состояние одинаково — рассинхрон в статусах путает сильнее,
// чем их отсутствие.

import { Instagram, Youtube, Check, X, Clock, Loader2 } from 'lucide-react';
import type { Platform, PublishState } from '@/types/video';

// Внутренних статусов пайплайна девять; человеку нужны четыре состояния.
const STAGE_LABELS: Record<string, string> = {
  pending: 'В очереди',
  queued: 'В очереди',
  tts: 'Озвучка',
  tts_done: 'Озвучка готова',
  subs: 'Субтитры',
  subs_done: 'Субтитры готовы',
  bg: 'Подбор фона',
  bg_done: 'Фон готов',
  composing: 'Сборка видео',
  done: 'Готов',
  failed: 'Ошибка',
};

export function stageLabel(status: string): string {
  return STAGE_LABELS[status] || status;
}

export function isActive(status: string): boolean {
  return status !== 'done' && status !== 'failed';
}

export function StatusBadge({ status }: { status: string }) {
  const done = status === 'done';
  const failed = status === 'failed';
  const cls = done
    ? 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30'
    : failed
      ? 'text-red-300 bg-red-500/10 border-red-500/30'
      : 'text-amber-300 bg-amber-500/10 border-amber-500/30';
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-bold ${cls}`}>
      {!done && !failed && <Loader2 size={11} className="animate-spin" />}
      {done && <Check size={11} />}
      {failed && <X size={11} />}
      {stageLabel(status)}
    </span>
  );
}

// Бейдж площадки. Серый = не публиковали, жёлтый = в очереди,
// зелёный = опубликовано, красный = упало.
export function PlatformBadge({ platform, state }: { platform: Platform; state?: string }) {
  const Icon = platform === 'instagram' ? Instagram : Youtube;
  const name = platform === 'instagram' ? 'Instagram' : 'YouTube';
  const cls =
    state === 'done'
      ? 'text-emerald-300 bg-emerald-500/10 border-emerald-500/30'
      : state === 'failed'
        ? 'text-red-300 bg-red-500/10 border-red-500/30'
        : state
          ? 'text-amber-300 bg-amber-500/10 border-amber-500/30'
          : 'text-slate-500 bg-white/[0.02] border-white/[0.06]';
  return (
    <span
      className={`inline-flex items-center gap-1 px-2 py-1 rounded-lg border text-[10px] font-bold ${cls}`}
      title={state ? `${name}: ${state}` : `${name}: не публиковался`}
    >
      <Icon size={11} />
      {state === 'done' && <Check size={10} />}
      {state === 'failed' && <X size={10} />}
      {state && state !== 'done' && state !== 'failed' && <Clock size={10} />}
    </span>
  );
}

export function PlatformBadges({ state }: { state: PublishState }) {
  return (
    <span className="inline-flex items-center gap-1.5">
      <PlatformBadge platform="instagram" state={state?.instagram} />
      <PlatformBadge platform="youtube" state={state?.youtube} />
    </span>
  );
}

// Цветная плашка стиля из реальной палитры бэка — видно, как ролик выглядит.
export function StylePill({ title, bg, accent }: { title?: string | null; bg?: string; accent?: string }) {
  if (!title) return null;
  return (
    <span
      className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-md text-[10px] font-bold border"
      style={{
        background: bg ? `${bg}CC` : 'rgba(255,255,255,0.03)',
        borderColor: accent ? `${accent}55` : 'rgba(255,255,255,0.08)',
        color: accent || '#94a3b8',
      }}
    >
      {title}
    </span>
  );
}

export function formatDate(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleString('ru-RU', {
    day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit',
  });
}

export function formatTimeMsk(iso?: string | null): string {
  if (!iso) return '—';
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '—';
  return d.toLocaleTimeString('ru-RU', {
    hour: '2-digit', minute: '2-digit', timeZone: 'Europe/Moscow',
  });
}

// Относительный путь /media/... -> абсолютный URL API-домена.
// Видео и превью отдаёт nginx с api.quantbet.ru, а не Next.js.
export function mediaSrc(url?: string | null): string {
  if (!url) return '';
  if (url.startsWith('http')) return url;
  const base = process.env.NEXT_PUBLIC_API_URL?.replace(/\/api\/v1\/?$/, '') || '';
  return `${base}${url}`;
}
