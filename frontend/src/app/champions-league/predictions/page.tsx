import type { Metadata } from 'next';
import SeoContentPage from '@/components/SeoContentPage';
import { getSeoPageByUrl, metadataFromSeoPage } from '@/lib/seoPage';

const PAGE_URL = '/champions-league/predictions';

const FALLBACK = {
  title: 'Прогнозы на Лигу чемпионов: матчи, вероятности и аналитика',
  description: 'Прогнозы на матчи Лиги чемпионов: модельные вероятности QuantBet, fair odds, коэффициенты, value-сигналы и аналитика футбольного рынка.',
  path: PAGE_URL,
};

export const dynamic = 'force-dynamic';

export async function generateMetadata(): Promise<Metadata> {
  const seoPage = await getSeoPageByUrl(PAGE_URL);
  return metadataFromSeoPage(seoPage, FALLBACK);
}

export default function Page() {
  return (
    <SeoContentPage
      url={PAGE_URL}
      fallbackTitle={FALLBACK.title}
      fallbackDescription={FALLBACK.description}
    />
  );
}
