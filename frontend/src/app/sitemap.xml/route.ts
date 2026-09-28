export const dynamic = 'force-dynamic';
export const revalidate = 1800;

const siteUrl = 'https://quantbet.ru';

export async function GET() {
  const now = new Date().toISOString();

  const sitemaps = [
    { loc: `${siteUrl}/sitemap-static.xml`, lastmod: now, priority: 1.0 },
    { loc: `${siteUrl}/sitemap-breakdowns.xml`, lastmod: now, priority: 0.95 },
    { loc: `${siteUrl}/sitemap-content.xml`, lastmod: now, priority: 0.8 },
    { loc: `${siteUrl}/sitemap-matches.xml`, lastmod: now, priority: 0.7 },
  ];

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${sitemaps.map(s => `  <sitemap>
    <loc>${s.loc}</loc>
    <lastmod>${s.lastmod}</lastmod>
  </sitemap>`).join('\n')}
</sitemapindex>`;

  return new Response(xml, {
    status: 200,
    headers: {
      'Content-Type': 'application/xml; charset=utf-8',
      'Cache-Control': 'public, s-maxage=1800, stale-while-revalidate=3600',
      'X-Robots-Tag': 'index, follow',
    },
  });
}
