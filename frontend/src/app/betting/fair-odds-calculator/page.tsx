import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Fair Odds Calculator — что такое справедливый коэффициент',
  description:
    'Гайд по fair odds: что такое справедливый коэффициент, как он связан с model probability, value betting, implied probability и betting edge.',
  alternates: {
    canonical: '/betting/fair-odds-calculator',
  },
  openGraph: {
    title: 'Fair Odds Calculator — что такое справедливый коэффициент',
    description:
      'Справедливый коэффициент, fair odds, implied probability, edge и value betting.',
    url: '/betting/fair-odds-calculator',
  },
};

export default function FairOddsCalculatorPage() {
  const title = 'Что такое fair odds и справедливый коэффициент';
  const description =
    'Объясняем, как рассчитывается fair odds, зачем нужен справедливый коэффициент и как он помогает искать value bets.';
  const url = 'https://quantbet.ru/betting/fair-odds-calculator';

  return (
    <SeoPageLayout
      badge="FAIR ODDS / TRUE PRICE / VALUE BETTING"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Fair Odds', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое fair odds</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Fair odds — это справедливый коэффициент, рассчитанный на основе вашей model probability.
          </p>
          <p>
            Если модель считает вероятность исхода 50%, fair odds равны 2.00. Если рыночный коэффициент выше, появляется потенциальный value bet.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Зачем нужен fair odds analysis</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Чтобы понимать реальную цену исхода по модели.</p>
          <p>Чтобы сравнивать true price и bookmaker odds.</p>
          <p>Чтобы находить edge и value bets.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/odds-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          Анализ коэффициентов
        </Link>
        {', '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied Probability
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}