import type { Metadata } from 'next';
import SeoContentPage from '@/components/SeoContentPage';
import { getSeoPageByUrl, metadataFromSeoPage } from '@/lib/seoPage';

const PAGE_URL = '/predictions/today';

const FALLBACK = {
  title: 'Прогнозы на футбол сегодня: preview матчей и модельная аналитика',
  description:
    'Публичные preview-прогнозы на футбольные матчи: модельный сценарий, контекст коэффициентов, fair odds и переход к полной аналитике QuantBet.',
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
