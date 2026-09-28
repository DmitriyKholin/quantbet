export const dynamic = 'force-dynamic';
export const revalidate = 1800;

const siteUrl = 'https://quantbet.ru';

type SeoIndexUrl = {
  url: string;
  slug?: string;
  indexable?: boolean;
  priority?: number;
  changefreq?: string;
};

type SeoIndex = {
  teams?: SeoIndexUrl[];
  leagues?: SeoIndexUrl[];
  champions_league?: {
    pages?: SeoIndexUrl[];
    teams?: SeoIndexUrl[];
  };
};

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
  const now = new Date().toISOString();
  const items: Array<{ url: string; priority: number; changefreq: string }> = [];

  if (index) {
    // Champions League hub pages
    for (const page of index.champions_league?.pages || []) {
      if (page.indexable !== false) {
        items.push({
          url: page.url,
          priority: page.priority ?? 0.92,
          changefreq: page.changefreq || 'daily',
        });
      }
    }

    // Champions League teams
    for (const team of index.champions_league?.teams || []) {
      if (team.indexable !== false) {
        items.push({
          url: team.url,
          priority: team.priority ?? 0.84,
          changefreq: team.changefreq || 'daily',
        });
      }
    }

    // Regular teams (limit to published only)
    for (const team of (index.teams || []).filter(t => t.indexable !== false).slice(0, 150)) {
      items.push({
        url: team.url,
        priority: team.priority ?? 0.74,
        changefreq: team.changefreq || 'daily',
      });
    }

    // Leagues
    for (const league of (index.leagues || []).filter(l => l.indexable !== false)) {
      items.push({
        url: league.url,
        priority: league.priority ?? 0.76,
        changefreq: league.changefreq || 'daily',
      });
    }
  }

  // Always include /breakdowns landing
  items.push({ url: '/breakdowns', priority: 0.92, changefreq: 'hourly' });

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${items.map(item => `  <url>
    <loc>${siteUrl}${escapeXml(item.url)}</loc>
    <lastmod>${now}</lastmod>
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
