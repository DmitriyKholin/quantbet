import type { Metadata } from 'next';
import SeoContentPage from '@/components/SeoContentPage';
import { getSeoPageByUrl, metadataFromSeoPage } from '@/lib/seoPage';

const PAGE_URL = '/predictions';

const FALLBACK = {
  title: 'Прогнозы на футбол: модельные сценарии и аналитика матчей',
  description:
    'Прогнозы на футбол от QuantBet: публичные preview-разборы матчей, модельные сценарии, fair odds, value-подход и ссылки на полную аналитику в терминале.',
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
