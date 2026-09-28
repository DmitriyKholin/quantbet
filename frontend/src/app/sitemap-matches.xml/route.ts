export const dynamic = 'force-dynamic';
export const revalidate = 1800;

const siteUrl = 'https://quantbet.ru';

type SeoIndexUrl = {
  url: string;
  match_date?: string;
  seo_score?: number;
  indexable?: boolean;
  priority?: number;
  changefreq?: string;
};

type SeoIndex = {
  matches?: SeoIndexUrl[];
  champions_league?: {
    matches?: SeoIndexUrl[];
  };
};

function safeDate(value?: string | null) {
  if (!value) return new Date();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? new Date() : date;
}

async function fetchSeoIndex(): Promise<SeoIndex | null> {
  const candidates = [
    process.env.SEO_API_INTERNAL_URL,
    process.env.API_INTERNAL_URL,
    'http://api:8000/api/v1',
    'http://quant_api:8000/api/v1',
  ].filter(Boolean) as string[];

  for (const base of candidates) {
    try {
      const res = await fetch(`${base}/seo/cached-index`, {
        cache: 'no-store',
        signal: AbortSignal.timeout(8000),
      });
      if (!res.ok) continue;
      return await res.json();
    } catch {}
  }
  return null;
}

function escapeXml(s: string) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export async function GET() {
  const index = await fetchSeoIndex();
  const items: Array<{ url: string; lastmod: string; priority: number; changefreq: string }> = [];

  if (index) {
    // Regular matches — only top 300 by seo_score
    const regularMatches = (index.matches || [])
      .filter(m => m.indexable !== false)
      .sort((a, b) => (b.seo_score ?? 0) - (a.seo_score ?? 0))
      .slice(0, 300);

    for (const match of regularMatches) {
      items.push({
        url: match.url,
        lastmod: safeDate(match.match_date).toISOString(),
        priority: match.priority ?? Math.min(0.78, Math.max(0.60, (match.seo_score ?? 60) / 100)),
        changefreq: match.changefreq || 'daily',
      });
    }

    // Champions League matches — higher priority, all included
    for (const match of index.champions_league?.matches || []) {
      if (match.indexable !== false) {
        items.push({
          url: match.url,
          lastmod: safeDate(match.match_date).toISOString(),
          priority: match.priority ?? 0.88,
          changefreq: match.changefreq || 'daily',
        });
      }
    }
  }

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${items.map(item => `  <url>
    <loc>${siteUrl}${escapeXml(item.url)}</loc>
    <lastmod>${item.lastmod}</lastmod>
    <changefreq>${item.changefreq}</changefreq>
    <priority>${item.priority.toFixed(2)}</priority>
  </url>`).join('\n')}
</urlset>`;

  return new Response(xml, {
    status: 200,
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
      'Cache-Control': 'public, s-maxage=1800, stale-while-revalidate=3600',
      'X-Robots-Tag': 'index, follow',
    },
  });
}
