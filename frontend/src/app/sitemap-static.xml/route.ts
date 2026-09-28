import { GLOSSARY_ENTRIES, STATIC_PROGRAMMATIC_ROUTES } from '@/lib/programmatic-seo';

export const dynamic = 'force-dynamic';
export const revalidate = 3600;

const siteUrl = 'https://quantbet.ru';

const staticRoutes = [
  { url: '/', priority: 1.0, changefreq: 'daily' },
  { url: '/pricing', priority: 0.95, changefreq: 'weekly' },
  { url: '/faq', priority: 0.85, changefreq: 'weekly' },
  { url: '/contact', priority: 0.75, changefreq: 'monthly' },
  
  { url: '/tools', priority: 0.95, changefreq: 'weekly' },
  { url: '/tools/kelly-calculator', priority: 0.95, changefreq: 'weekly' },
  { url: '/tools/value-bet-calculator', priority: 0.95, changefreq: 'weekly' },
  { url: '/tools/implied-probability-calculator', priority: 0.95, changefreq: 'weekly' },
  
  { url: '/guides/ai-match-analysis', priority: 0.9, changefreq: 'monthly' },
  { url: '/guides/betting-edge', priority: 0.9, changefreq: 'monthly' },
  { url: '/guides/closing-line-value', priority: 0.9, changefreq: 'monthly' },
  { url: '/guides/implied-probability', priority: 0.9, changefreq: 'monthly' },
  { url: '/guides/what-is-value-betting', priority: 0.9, changefreq: 'monthly' },
  
  { url: '/features/ai-match-analysis', priority: 0.85, changefreq: 'monthly' },
  { url: '/features/backtesting', priority: 0.85, changefreq: 'monthly' },
  { url: '/features/bankroll-management', priority: 0.85, changefreq: 'monthly' },
  { url: '/features/clv-tracking', priority: 0.85, changefreq: 'monthly' },
  { url: '/features/value-bets', priority: 0.85, changefreq: 'monthly' },
  
  { url: '/betting', priority: 0.9, changefreq: 'weekly' },
  { url: '/betting/closing-line-value', priority: 0.85, changefreq: 'weekly' },
  { url: '/betting/fair-odds', priority: 0.85, changefreq: 'weekly' },
  { url: '/betting/fair-odds-calculator', priority: 0.85, changefreq: 'weekly' },
  { url: '/betting/implied-probability-calculator', priority: 0.85, changefreq: 'weekly' },
  { url: '/betting/odds-analysis', priority: 0.85, changefreq: 'weekly' },
  { url: '/betting/value-betting', priority: 0.85, changefreq: 'weekly' },
  
  { url: '/sports/football', priority: 0.8, changefreq: 'weekly' },
  { url: '/sports/sports-betting', priority: 0.8, changefreq: 'weekly' },
  
  { url: '/analysis/football-analytics', priority: 0.8, changefreq: 'weekly' },
  { url: '/analysis/football-matches', priority: 0.8, changefreq: 'weekly' },
  
  { url: '/predictions/football', priority: 0.85, changefreq: 'daily' },
  { url: '/predictions/today', priority: 0.85, changefreq: 'daily' },
  
  { url: '/legal/privacy', priority: 0.4, changefreq: 'yearly' },
  { url: '/legal/responsible-gambling', priority: 0.4, changefreq: 'yearly' },
  { url: '/legal/terms', priority: 0.4, changefreq: 'yearly' },
  
  ...STATIC_PROGRAMMATIC_ROUTES.map(url => ({ url, priority: 0.75, changefreq: 'weekly' })),
];

function escapeXml(s: string) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export async function GET() {
  const now = new Date().toISOString();
  
  const glossaryUrls = GLOSSARY_ENTRIES.map(e => ({
    url: `/glossary/${e.slug}`,
    priority: 0.75,
    changefreq: 'monthly',
  }));

  const allUrls = [...staticRoutes, ...glossaryUrls];

  const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${allUrls.map(item => `  <url>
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
      'Cache-Control': 'public, s-maxage=3600, stale-while-revalidate=7200',
      'X-Robots-Tag': 'index, follow',
    },
  });
}
