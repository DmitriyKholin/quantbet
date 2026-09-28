import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Fair Odds — как считать справедливый коэффициент',
  description:
    'Что такое fair odds в ставках на спорт, как перевести вероятность в справедливый коэффициент и использовать это для оценки value bet.',
  alternates: {
    canonical: '/betting/fair-odds',
  },
  openGraph: {
    title: 'Fair Odds — как считать справедливый коэффициент',
    description:
      'Гайд по fair odds: перевод вероятности в коэффициент, сравнение с линией букмекера и поиск value.',
    url: '/betting/fair-odds',
  },
};

export default function FairOddsPage() {
  const title = 'Fair odds: как считать справедливый коэффициент в ставках';
  const description =
    'Объясняем, что такое fair odds, как получить справедливую цену из вашей вероятности и как сравнивать её с коэффициентом букмекера.';
  const url = 'https://quantbet.ru/betting/fair-odds';

  return (
    <SeoPageLayout
      badge="FAIR ODDS / PROBABILITY / VALUE"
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
            Fair odds — это справедливый коэффициент, который соответствует вашей оценке вероятности события без маржи букмекера.
          </p>
          <p>
            Если вероятность события по вашей модели равна 50%, справедливый коэффициент будет 2.00.
          </p>
          <p>
            Если вероятность 40%, fair odds равны 2.50. Формула: <strong className="text-white">fair odds = 1 / probability</strong>.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как использовать fair odds</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Сравнивайте свою fair price с линией букмекера.
          </p>
          <p>
            Если букмекер даёт коэффициент выше, чем ваш fair odds, потенциально это value.
          </p>
          <p>
            Например, если ваша модель говорит о fair odds 2.20, а на рынке доступно 2.35, цена может быть выгодной.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Связь с implied probability</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Implied probability показывает, какую вероятность закладывает букмекер в коэффициент.
          </p>
          <p>
            Fair odds, наоборот, показывают, какой коэффициент следует из вашей вероятности.
          </p>
          <p>
            Сравнение этих двух величин — базовая логика value betting и оценки betting edge.
          </p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied probability
        </Link>
        {', '}
        <Link href="/betting/value-betting" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value betting
        </Link>
        {', '}
        <Link href="/betting/closing-line-value" className="text-blue-400 hover:text-blue-300 transition-colors">
          CLV
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}
