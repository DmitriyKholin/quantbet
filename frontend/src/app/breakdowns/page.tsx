import type { Metadata } from 'next';
import Link from 'next/link';
import { ArrowRight, BrainCircuit, LineChart, ShieldCheck, Sparkles } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const dynamic = 'force-dynamic';
export const revalidate = 300;

export const metadata: Metadata = {
  title: { absolute: 'Разборы матчей | QuantBet — футбольная аналитика до и после игры' },
  description:
    'Pre-match и post-match разборы футбольных матчей от QuantBet: xG, вероятности, форма команд, контекст, сценарии игры и аккуратная математика без театра эмоций.',
  alternates: { canonical: '/breakdowns' },
  openGraph: {
    title: 'Разборы матчей | QuantBet',
    description:
      'Фирменные разборы QuantBet до и после матчей: модель, контекст, xG, вероятности и немного британского скепсиса к футбольным сказкам.',
    url: '/breakdowns',
    type: 'website',
  },
};

type Breakdown = {
  id: number;
  match_id?: number | null;
  slug: string;
  title: string;
  status?: string | null;
  created_at?: string | null;
  article_type?: string | null;
  data_json?: Record<string, any> | null;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.API_URL ||
  'http://api:8000/api/v1';

async function getBreakdowns(): Promise<Breakdown[]> {
  try {
    const res = await fetch(`${API_BASE}/breakdowns?limit=50`, {
      next: { revalidate: 300 },
    });

    if (!res.ok) {
      return [];
    }

    const data = await res.json();

    if (!Array.isArray(data)) {
      return [];
    }

    return data.filter((item) => item && item.slug && item.title);
  } catch {
    return [];
  }
}

function formatDate(value?: string | null) {
  if (!value) return 'скоро';

  try {
    return new Intl.DateTimeFormat('ru-RU', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
    }).format(new Date(value));
  } catch {
    return 'скоро';
  }
}

function labelArticleType(item: Breakdown): string {
  const type = item.article_type || item.data_json?.article_type;

  if (type === 'post_match') return 'ПОСЛЕ МАТЧА';
  if (type === 'pre_match') return 'ДО МАТЧА';
  if (type === 'transfer') return 'ТРАНСФЕРЫ';

  return 'РАЗБОР';
}


function statusLabel(status?: string | null) {
  if (status === 'published') return 'Опубликовано';
  if (status === 'draft') return 'Разбор';
  if (status === 'post_match') return 'Post-match';
  if (status === 'pre_match') return 'Pre-match';
  return 'Разбор';
}

const previewCards = [
  {
    icon: BrainCircuit,
    title: 'Перед матчем: где начинается нерв',
    text:
      'Перед игрой ищем не волшебный знак, а живой сценарий: кто задавит темп, кто переждёт и где матч может сорваться в хаос.',
  },
  {
    icon: LineChart,
    title: 'Post-match: вскрытие без драматической музыки',
    text:
      'После финального свистка сравниваем ожидания с реальностью: xG, темп, моменты, ошибки и те самые эпизоды, после которых тренеры говорят «нам чуть не повезло».',
  },
  {
    icon: ShieldCheck,
    title: 'Футбол без позы пророка',
    text:
      'Мы не изображаем хрустальный шар. Смотрим на игру, нерв, детали и те мелочи, из которых потом делают большие легенды.',
  },
];

export default async function BreakdownsPage() {
  const breakdowns = await getBreakdowns();

  return (
    <SeoPageLayout
      badge="SMART MONEY / MATCH BREAKDOWNS"
      title="Разборы матчей"
      description="Живые разборы матчей QuantBet: футбольный нерв, сценарии игры и честный взгляд без театра уверенности."
    >
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4 md:gap-5">
        {previewCards.map((card) => {
          const Icon = card.icon;

          return (
            <article
              key={card.title}
              className="rounded-3xl border border-white/[0.08] bg-white/[0.03] p-5 md:p-6 shadow-[0_0_40px_rgba(15,23,42,0.35)]"
            >
              <div className="mb-4 inline-flex h-11 w-11 items-center justify-center rounded-2xl bg-blue-500/10 text-blue-300 ring-1 ring-blue-500/20">
                <Icon size={21} />
              </div>
              <h2 className="text-base md:text-lg font-black text-white tracking-tight">
                {card.title}
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-400">
                {card.text}
              </p>
            </article>
          );
        })}
      </section>

      <section className="mt-8 md:mt-10">
        <div className="mb-5 flex flex-col gap-2 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-cyan-400/15 bg-cyan-400/10 px-3 py-1 text-[10px] font-black uppercase tracking-[0.18em] text-cyan-300">
              <Sparkles size={13} />
              
            </div>
            <h2 className="mt-4 text-2xl md:text-3xl font-black tracking-tight text-white">
              Свежие разборы
            </h2>
          </div>
          </div>

        {breakdowns.length > 0 ? (
          <div className="grid grid-cols-1 gap-4">
            {breakdowns.map((item) => (
              <Link
                key={item.slug}
                href={`/breakdowns/${item.slug}`}
                className="group rounded-3xl border border-white/[0.08] bg-white/[0.035] p-5 md:p-6 transition-all hover:-translate-y-0.5 hover:border-blue-400/30 hover:bg-blue-500/[0.06] hover:shadow-[0_0_45px_rgba(59,130,246,0.12)]"
              >
                <div className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
                  <div className="min-w-0">
                    <div className="mb-3 flex flex-wrap items-center gap-2">
                      <span className="rounded-full border border-blue-400/20 bg-blue-400/10 px-3 py-1 text-[10px] font-black uppercase tracking-[0.16em] text-blue-300">
                        {statusLabel(item.status)}
                      </span>
                      <span className="text-xs font-medium text-slate-500">
                      <span className="rounded-full border border-blue-400/30 bg-blue-500/10 px-2.5 py-1 text-[11px] font-semibold uppercase tracking-wide text-blue-200">
                        {labelArticleType(item)}
                      </span>

                        {formatDate(item.created_at)}
                      </span>
                    </div>

                    <h3 className="text-xl md:text-2xl font-black tracking-tight text-white group-hover:text-blue-100">
                      {item.title}
                    </h3>

                    <p className="mt-3 max-w-3xl text-sm md:text-base leading-relaxed text-slate-400">
                      Короткий футбольный разбор без канцелярита, пустых обещаний и позы всезнающего эксперта.
                    </p>
                  </div>

                  <div className="inline-flex shrink-0 items-center gap-2 text-sm font-black text-cyan-300">
                    Читать разбор
                    <ArrowRight size={16} className="transition-transform group-hover:translate-x-1" />
                  </div>
                </div>
              </Link>
            ))}
          </div>
        ) : (
          <div className="rounded-3xl border border-dashed border-white/[0.12] bg-white/[0.025] p-6 md:p-8 text-center">
            <p className="text-lg md:text-xl font-black text-white">
              Пока пусто. Генератор, видимо, ушёл за чаем.
            </p>
            <p className="mx-auto mt-3 max-w-2xl text-sm md:text-base leading-relaxed text-slate-400">
              Раздел уже подключён к API. Следующий шаг — включить генератор статей через LLM:
              модель берёт матч, вероятности, коэффициенты, контекст и публикует разбор автоматически.
              Модель показывает картину без лишнего шума и громких обещаний.
            </p>
          </div>
        )}
      </section>

      <section className="mt-8 md:mt-10 rounded-[2rem] border border-cyan-400/15 bg-gradient-to-br from-cyan-500/10 via-blue-500/5 to-transparent p-6 md:p-8">
        <div className="max-w-3xl">
          <h2 className="text-2xl md:text-3xl font-black tracking-tight text-white">
            Хватит гадать на кофейной гуще.
          </h2>
          <p className="mt-3 text-sm md:text-base leading-relaxed text-slate-300">
            Если хочешь видеть такие сигналы не после хайпа в телеграме, а в реальном времени —
            подключай QuantBet. Толпа покупает эмоции. Smart money покупает вероятность.
          </p>
          <div className="mt-6 flex flex-col gap-3 sm:flex-row">
            <Link
              href="/pricing"
              className="inline-flex items-center justify-center rounded-full bg-white px-5 py-3 text-sm font-black text-slate-950 transition hover:-translate-y-0.5 hover:bg-slate-200"
            >
              Подключить QuantBet
            </Link>
            <Link
              href="/features/value-bets"
              className="inline-flex items-center justify-center rounded-full border border-white/[0.1] bg-white/[0.03] px-5 py-3 text-sm font-black text-slate-200 transition hover:border-blue-400/30 hover:bg-blue-500/10"
            >
              Как QuantBet ищет расхождения
            </Link>
          </div>
        </div>
      </section>
    </SeoPageLayout>
  );
}
