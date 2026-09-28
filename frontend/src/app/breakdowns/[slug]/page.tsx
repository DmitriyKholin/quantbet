import type { Metadata } from 'next';
import Link from 'next/link';
import { ArticleCta } from '@/components/ui/article-cta';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

const SITE_URL = 'https://quantbet.ru';

const API_BASE =
  process.env.API_BASE ||
  process.env.NEXT_PUBLIC_API_BASE ||
  'http://api:8000';

type Breakdown = {
  id?: number | string | null;
  match_id?: number | string | null;
  slug: string;
  title?: string | null;
  excerpt?: string | null;
  content?: string | null;
  related?: Array<{ slug: string; title?: string | null }> | null;
  body?: string | null;
  verdict?: string | null;
  status?: string | null;
  created_at?: string | null;
  updated_at?: string | null;
  data_json?: Record<string, any> | null;
  article_type?: string | null;
  content_source?: string | null;
  source_name?: string | null;
  source_title?: string | null;
  source_url?: string | null;
  published_at?: string | null;
  seo_keywords?: string[] | null;
};

function cleanText(value: unknown): string {
  if (typeof value !== 'string') return '';
  return value.trim();
}

function stripServiceHeadings(value: string): string {
  if (typeof value !== 'string' || !value.trim()) return value;

  const BAD_EXACT = new Set([
    'источник',
    'что произошло',
    'почему это важно',
    'почему это стоит смотреть',
    'почему это стоит смотреть?',
    'главный нерв',
    'логичные сценарии',
    'что дальше',
    'контекст',
    'вывод',
    'итог',
  ]);

  const lines = value.split(/\r?\n/);
  const kept: string[] = [];

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) {
      kept.push(raw);
      continue;
    }

    const textOnly = line.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();
    const norm = textOnly.replace(/[:：]\s*$/, '').toLowerCase();

    if (BAD_EXACT.has(norm)) continue;
    if (/^источник\s*[:：-]/i.test(textOnly)) continue;

    kept.push(raw);
  }

  return kept.join('\n').replace(/\n{3,}/g, '\n\n').trim();
}

function stripMarkdown(value: string): string {
  return value
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '$1')
    .replace(/[#>*_`~]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function makeDescription(article: Breakdown): string {
  const explicit = cleanText(article.excerpt);
  if (explicit) return stripMarkdown(explicit).slice(0, 170);

  const verdict = cleanText(article.verdict || article.data_json?.verdict);
  if (verdict) return stripMarkdown(verdict).slice(0, 170);

  return 'Футбольный разбор QuantBet: контекст матча, сценарии игры и аналитика.';
}

function formatDate(value?: string | null): string | null {
  if (!value) return null;

  try {
    return new Intl.DateTimeFormat('ru-RU', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(value));
  } catch {
    return null;
  }
}

function labelArticleType(article: Breakdown): string {
  const type = article.article_type || article.data_json?.article_type;

  if (type === 'post_match') return 'ПОСЛЕ МАТЧА';
  if (type === 'pre_match') return 'ДО МАТЧА';
  if (type === 'transfer') return 'ТРАНСФЕРЫ';

  return 'РАЗБОР';
}

function normalizeApiBase(base: string): string {
  return base.replace(/\/$/, '');
}

function safeDecodeSlug(value: string): string {
  try {
    return decodeURIComponent(value);
  } catch {
    return value;
  }
}

async function getBreakdown(slug: string): Promise<Breakdown | null> {
  const rawSlug = String(slug || '').trim();
  const decodedSlug = safeDecodeSlug(rawSlug);

  const slugPaths = Array.from(
    new Set([
      encodeURIComponent(decodedSlug),
      decodedSlug,
      rawSlug,
    ].filter(Boolean))
  );

  const bases = Array.from(
    new Set([
      API_BASE,
      'http://api:8000/api/v1',
      'http://api:8000',
    ].filter(Boolean).map((base) => String(base).replace(/\/$/, '')))
  );

  for (const base of bases) {
    for (const slugPath of slugPaths) {
      try {
        const res = await fetch(`${base}/breakdowns/${slugPath}`, {
          cache: 'no-store',
        });

        if (!res.ok) {
          continue;
        }

        const data = await res.json();

        if (data && data.slug && data.title) {
          return data as Breakdown;
        }
      } catch {
        continue;
      }
    }
  }

  return null;
}

function renderMarkdownish(content: string) {
  const bannedHeadings = new Set([
    'почему это стоит смотреть',
    'почему это стоит смотреть?',
    'главный нерв',
    'логичные сценарии',
    'источник',
  ]);

  const lines = content
    .split(/\n+/)
    .map((line) => line.trim())
    .filter(Boolean)
    .filter((line) => {
      const normalized = line
        .replace(/^#{1,6}\s+/, '')
        .replace(/[:：]\s*$/, '')
        .trim()
        .toLowerCase();

      if (normalized.startsWith('источник')) return false;
      return !bannedHeadings.has(normalized);
    });

  return lines.map((line, index) => {
    if (line.startsWith('### ')) {
      return (
        <h3 key={index} className="mt-8 text-xl font-semibold text-white">
          {line.replace(/^###\s+/, '')}
        </h3>
      );
    }

    if (line.startsWith('## ')) {
      return (
        <h2 key={index} className="mt-10 text-2xl font-semibold text-white">
          {line.replace(/^##\s+/, '')}
        </h2>
      );
    }

    if (line.startsWith('# ')) {
      return (
        <h2 key={index} className="mt-10 text-2xl font-semibold text-white">
          {line.replace(/^#\s+/, '')}
        </h2>
      );
    }

    const parts: React.ReactNode[] = [];
    const regex = /\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g;
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = regex.exec(line)) !== null) {
      if (match.index > lastIndex) {
        parts.push(line.slice(lastIndex, match.index));
      }

      parts.push(
        <a
          key={`${index}-${match.index}`}
          href={match[2]}
          target="_blank"
          rel="nofollow noopener noreferrer"
          className="text-blue-300 underline decoration-blue-400/50 underline-offset-4 hover:text-blue-200"
        >
          {match[1]}
        </a>
      );

      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < line.length) {
      parts.push(line.slice(lastIndex));
    }

    return (
      <p key={index} className="text-base leading-8 text-slate-300">
        {parts.length ? parts : line}
      </p>
    );
  });
}

export async function generateMetadata(
  { params }: { params: Promise<{ slug: string }> }
): Promise<Metadata> {
  const resolvedParams = await params;
  const article = await getBreakdown(resolvedParams.slug);

  if (!article) {
    return {
      title: 'Разбор не найден | QuantBet',
      robots: { index: false, follow: false },
    };
  }

  const title = cleanText(article.title) || 'Разбор QuantBet';
  const description = makeDescription(article);

  return {
    title: `${title} | Разбор QuantBet`,
    description,
    alternates: {
      canonical: `/breakdowns/${article.slug}`,
    },
    openGraph: {
      title,
      description,
      url: `/breakdowns/${article.slug}`,
      type: 'article',
    },
  };
}

export default async function BreakdownPage(
  { params }: { params: Promise<{ slug: string }> }
) {
  const resolvedParams = await params;
  const article = await getBreakdown(resolvedParams.slug);

  if (!article) {
    return (
      <main className="min-h-screen bg-[#030712] px-4 py-10 text-slate-50">
        <section className="mx-auto max-w-3xl rounded-3xl border border-amber-400/20 bg-amber-500/10 p-6 md:p-8">
          <h1 className="text-2xl font-bold text-white">Разбор временно недоступен</h1>
          <p className="mt-3 text-base leading-7 text-slate-300">
            Страница существует, но frontend сейчас не получил данные статьи от API. Показываем техническую заглушку вместо ложного 404.
          </p>
          <Link
            href="/breakdowns"
            className="mt-6 inline-flex rounded-full bg-white px-5 py-3 text-sm font-bold text-slate-950 transition hover:bg-slate-200"
          >
            Все разборы
          </Link>
        </section>
      </main>
    );
  }

  const title = cleanText(article.title) || 'Разбор QuantBet';
  const content = stripServiceHeadings(cleanText(article.content || article.body));
  const verdict = cleanText(article.verdict || article.data_json?.verdict);
  const dateLabel = formatDate(article.published_at || article.created_at);
  const keywords = article.seo_keywords || article.data_json?.seo_keywords || [];

  const description = makeDescription(article);
  const canonicalUrl = `${SITE_URL}/breakdowns/${article.slug}`;
  const datePublished = article.published_at || article.created_at || undefined;
  const dateModified = article.updated_at || article.published_at || article.created_at || undefined;

  return (
    <main className="min-h-screen bg-[#030712] text-slate-50 relative pb-24 md:pb-0">
      {/* SEO: structured data for search engines (Yandex/Google) */}
      <ArticleJsonLd
        title={title}
        description={description}
        url={canonicalUrl}
        datePublished={datePublished}
        dateModified={dateModified}
      />
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: SITE_URL },
          { name: 'Разборы', url: `${SITE_URL}/breakdowns` },
          { name: title, url: canonicalUrl },
        ]}
      />

      <section className="mx-auto w-full max-w-4xl px-4 py-10 sm:px-6 lg:px-8 lg:py-14">
        <div className="mb-8">
          <Link
            href="/breakdowns"
            className="inline-flex items-center text-sm font-medium text-slate-400 transition-colors hover:text-white"
          >
            ← Все разборы
          </Link>
        </div>

        <article className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 shadow-2xl shadow-black/30 sm:p-8 lg:p-10 relative z-10">
          <div className="mb-6 flex flex-wrap items-center gap-3">
            <span className="rounded-full border border-blue-400/30 bg-blue-500/10 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-blue-200">
              {labelArticleType(article)}
            </span>

            {article.status === 'archived' ? (
              <span className="rounded-full border border-amber-400/30 bg-amber-500/10 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-amber-200">
                Архив
              </span>
            ) : null}

            {dateLabel ? (
              <span className="text-sm text-slate-500">{dateLabel}</span>
            ) : null}
          </div>

          <h1 className="text-3xl font-bold tracking-tight text-white sm:text-4xl lg:text-5xl">
            {title}
          </h1>

          <div className="mt-10 space-y-5">
            {content ? (
              renderMarkdownish(content)
            ) : (
              <p className="text-base leading-8 text-slate-300">
                Текст разбора временно недоступен.
              </p>
            )}
          </div>

          {/* Врезной конверсионный блок всегда в конце статьи */}
          {content && <ArticleCta />}

          {verdict ? (
            <div className="mt-10 rounded-2xl border border-emerald-400/20 bg-emerald-500/10 p-5">
              <div className="text-sm font-semibold uppercase tracking-wide text-emerald-200">
                Вердикт
              </div>
              <p className="mt-2 text-base leading-7 text-emerald-50">
                {verdict}
              </p>
            </div>
          ) : null}

          {Array.isArray(keywords) && keywords.length > 0 ? (
            <div className="mt-8 flex flex-wrap gap-2">
              {keywords.slice(0, 8).map((keyword) => (
                <span
                  key={keyword}
                  className="rounded-full bg-white/5 px-3 py-1 text-xs text-slate-400"
                >
                  {keyword}
                </span>
              ))}
            </div>
          ) : null}

          <div className="mt-10 border-t border-white/10 pt-6">
            <p className="text-sm leading-6 text-slate-400">
              QuantBet показывает футбольные данные, контекст матча и аналитические сценарии.
              Больше живых разборов — в{' '}
              <a
                href="https://t.me/bald_charlatan"
                target="_blank"
                rel="noopener noreferrer"
                className="text-blue-300 underline decoration-blue-400/50 underline-offset-4 hover:text-blue-200"
              >
                Telegram-канале
              </a>
              .
            </p>
          </div>
        </article>

        {article.related && article.related.length > 0 ? (
          <aside className="mx-auto mt-10 max-w-4xl">
            <h2 className="mb-4 text-xl font-bold text-white">Читайте также</h2>
            <ul className="grid gap-3 sm:grid-cols-2">
              {article.related.map((r) => (
                <li key={r.slug}>
                  <Link
                    href={`/breakdowns/${r.slug}`}
                    className="block rounded-2xl border border-white/10 bg-white/[0.03] px-4 py-3 text-sm leading-6 text-blue-200 transition-colors hover:border-blue-400/40 hover:text-white"
                  >
                    {cleanText(r.title) || r.slug}
                  </Link>
                </li>
              ))}
            </ul>
          </aside>
        ) : null}
      </section>

      {/* Мобильная фиксированная кнопка регистрации */}
      <div className="fixed bottom-0 left-0 w-full z-50 p-4 bg-gradient-to-t from-[#030712] via-[#030712]/95 to-transparent pointer-events-none md:hidden">
        <div className="pointer-events-auto">
          <Link
            href="/register"
            className="flex w-full items-center justify-center gap-2 bg-blue-600 text-white font-black py-4 rounded-2xl shadow-[0_0_20px_rgba(37,99,235,0.4)] hover:bg-blue-500 transition-colors"
          >
            Узнать Fair Odds в терминале
          </Link>
        </div>
      </div>
    </main>
  );
}
