import type { Metadata } from 'next';
import SeoContentPage from '@/components/SeoContentPage';
import { getSeoPageByUrl, metadataFromSeoPage } from '@/lib/seoPage';

const PAGE_URL = '/champions-league/matches';

const FALLBACK = {
  title: 'Матчи Лиги чемпионов: прогнозы, коэффициенты и аналитика',
  description: 'Матчи Лиги чемпионов на QuantBet: прогнозы, коэффициенты, fair odds, value-сигналы и обновляемый модельный разбор.',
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
