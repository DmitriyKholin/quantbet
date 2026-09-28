export const dynamic = 'force-dynamic';
export const revalidate = 1800;

const siteUrl = 'https://quantbet.ru';

type BreakdownItem = {
  slug?: string | null;
  updated_at?: string | null;
  created_at?: string | null;
  published_at?: string | null;
  status?: string | null;
};

function safeDate(value?: string | null) {
  if (!value) return new Date();
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? new Date() : date;
}

async function fetchBreakdowns(): Promise<BreakdownItem[]> {
  const candidates = [
    process.env.API_INTERNAL_URL,
    'http://api:8000/api/v1',
    'http://quant_api:8000/api/v1',
  ].filter(Boolean) as string[];

  for (const base of candidates) {
    try {
      const res = await fetch(`${base}/breakdowns?limit=5000`, {
        cache: 'no-store',
        signal: AbortSignal.timeout(8000),
      });
      if (!res.ok) continue;
      const data = await res.json();
      if (Array.isArray(data)) return data;
      if (data?.items && Array.isArray(data.items)) return data.items;
    } catch {}
  }
  return [];
}

function escapeXml(s: string) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export async function GET() {
  const items = await fetchBreakdowns();
  const published = items.filter(item => item.slug && item.status !== 'failed' && item.status !== 'archived');

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${published.map(item => {
  const lastmod = safeDate(item.updated_at || item.published_at || item.created_at).toISOString();
  return `  <url>
    <loc>${siteUrl}/breakdowns/${escapeXml(item.slug!)}</loc>
    <lastmod>${lastmod}</lastmod>
    <changefreq>daily</changefreq>
    <priority>0.90</priority>
  </url>`;
}).join('\n')}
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
