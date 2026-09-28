import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Implied Probability Calculator — вероятность из коэффициента букмекера',
  description:
    'Как рассчитать implied probability из коэффициента букмекера, зачем это нужно для ставок на спорт, value betting, fair odds и edge analysis.',
  alternates: {
    canonical: '/betting/implied-probability-calculator',
  },
  openGraph: {
    title: 'Implied Probability Calculator — вероятность из коэффициента букмекера',
    description:
      'Implied probability, bookmaker odds, fair odds, edge и value betting.',
    url: '/betting/implied-probability-calculator',
  },
};

export default function ImpliedProbabilityCalculatorPage() {
  const title = 'Как считать implied probability из коэффициента букмекера';
  const description =
    'Гайд по implied probability: перевод odds в вероятность и использование этого расчета в betting analytics.';
  const url = 'https://quantbet.ru/betting/implied-probability-calculator';

  return (
    <SeoPageLayout
      badge="IMPLIED PROBABILITY / ODDS / CALCULATOR"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Implied Probability', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Формула implied probability</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Формула простая: <strong className="text-white">implied probability = 1 / odds</strong>.
          </p>
          <p>
            Коэффициент 2.00 = 50%, коэффициент 1.50 = 66.67%, коэффициент 3.00 = 33.33%.
          </p>
          <p>
            Этот расчет нужен для того, чтобы сравнить цену букмекера с оценкой модели.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Зачем это нужно в ставках</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Для оценки bookmaker odds.</p>
          <p>Для расчета betting edge.</p>
          <p>Для поиска value betting opportunities.</p>
          <p>Для fair odds comparison.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/odds-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          Анализ коэффициентов
        </Link>
        {', '}
        <Link href="/guides/implied-probability" className="text-blue-400 hover:text-blue-300 transition-colors">
          Гайд по implied probability
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}