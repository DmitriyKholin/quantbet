import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Анализ коэффициентов букмекеров — implied probability, edge и fair odds',
  description:
    'Как анализировать коэффициенты букмекеров: implied probability, fair odds, betting edge, market odds vs model probability и поиск value bets.',
  alternates: {
    canonical: '/betting/odds-analysis',
  },
  openGraph: {
    title: 'Анализ коэффициентов букмекеров — implied probability, edge и fair odds',
    description:
      'Разбор коэффициентов букмекеров, implied probability, fair odds и value betting.',
    url: '/betting/odds-analysis',
  },
};

export default function OddsAnalysisPage() {
  const title = 'Анализ коэффициентов букмекеров';
  const description =
    'Страница о том, как читать букмекерские коэффициенты, считать implied probability, искать fair odds и находить betting edge.';
  const url = 'https://quantbet.ru/betting/odds-analysis';

  return (
    <SeoPageLayout
      badge="BETTING / ODDS / IMPLIED PROBABILITY"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Анализ коэффициентов', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему анализ коэффициентов важнее эмоций</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Коэффициент букмекера — это цена, а не просто цифра. Чтобы понимать качество ставки, нужно переводить odds в implied probability и сравнивать их с модельной вероятностью.
          </p>
          <p>
            Именно на этом строится value betting и поиск ставок с перевесом.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что смотреть при анализе коэффициентов</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Implied probability каждой цены.</p>
          <p>Fair odds по модели.</p>
          <p>Разницу market vs model.</p>
          <p>Наличие положительного edge.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied Probability
        </Link>
        {', '}
        <Link href="/betting/fair-odds-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Fair Odds
        </Link>
        {', '}
        <Link href="/guides/betting-edge" className="text-blue-400 hover:text-blue-300 transition-colors">
          Betting Edge
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}