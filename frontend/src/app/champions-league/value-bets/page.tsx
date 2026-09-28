import type { Metadata } from 'next';
import SeoContentPage from '@/components/SeoContentPage';
import { getSeoPageByUrl, metadataFromSeoPage } from '@/lib/seoPage';

const PAGE_URL = '/champions-league/value-bets';

const FALLBACK = {
  title: 'Value bets Лиги чемпионов: поиск перевеса в линии',
  description: 'Value bets на матчи Лиги чемпионов: автоматический поиск расхождений между рынком и модельными вероятностями QuantBet.',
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
