import type { Metadata } from 'next';

export type SeoFaqItem = {
  question?: string;
  answer?: string;
};

export type SeoLinkItem = {
  title?: string;
  url?: string;
};

export type CachedSeoPage = {
  url: string;
  title: string;
  description: string;
  h1: string;
  intro?: string | null;
  plain_explanation?: string | null;
  faq_json?: SeoFaqItem[] | null;
  links_json?: SeoLinkItem[] | null;
  data_json?: Record<string, unknown> | null;
  canonical?: string | null;
  status?: string;
  indexable?: boolean;
  seo_score?: number;
  updated_at?: string | null;
  last_generated_at?: string | null;
};

const SITE_URL = (process.env.NEXT_PUBLIC_SITE_URL || 'https://quantbet.ru').replace(/\/$/, '');

function getApiBase(): string {
  return (
    process.env.INTERNAL_API_URL ||
    process.env.API_INTERNAL_URL ||
    process.env.API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    'http://api:8000/api/v1'
  ).replace(/\/$/, '');
}

export function withBrand(title: string): string {
  const clean = String(title || '').trim().replace(/\s+\|\s+QuantBet\s*$/i, '');
  if (!clean) return 'QuantBet';
  if (/^QuantBet(\s|\||$)/i.test(clean)) return clean;
  return `${clean} | QuantBet`;
}

export function absoluteUrl(pathOrUrl?: string | null): string {
  const value = String(pathOrUrl || '').trim();
  if (!value) return SITE_URL;
  if (/^https?:\/\//i.test(value)) return value;
  return `${SITE_URL}${value.startsWith('/') ? value : `/${value}`}`;
}

export async function getSeoPageByUrl(url: string): Promise<CachedSeoPage | null> {
  const normalizedUrl = url.startsWith('/') ? url : `/${url}`;
  const endpoint = `${getApiBase()}/seo/page-by-url?url=${encodeURIComponent(normalizedUrl)}`;

  try {
    const res = await fetch(endpoint, {
      next: { revalidate: 300 },
      headers: {
        Accept: 'application/json',
      },
    });

    if (!res.ok) return null;

    return (await res.json()) as CachedSeoPage;
  } catch {
    return null;
  }
}

export function metadataFromSeoPage(
  page: CachedSeoPage | null,
  fallback: {
    title: string;
    description: string;
    path: string;
  },
): Metadata {
  const rawTitle = page?.title || fallback.title;
  const title = withBrand(rawTitle);
  const description = page?.description || fallback.description;
  const canonical = absoluteUrl(page?.canonical || page?.url || fallback.path);
  const indexable = page?.indexable !== false && page?.status !== 'noindex';

  return {
    title: {
      absolute: title,
    },
    description,
    alternates: {
      canonical,
    },
    robots: {
      index: indexable,
      follow: true,
    },
    openGraph: {
      title,
      description,
      url: canonical,
      siteName: 'QuantBet',
      type: 'website',
    },
    twitter: {
      card: 'summary_large_image',
      title,
      description,
    },
  };
}
