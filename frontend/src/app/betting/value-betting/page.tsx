import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Value Betting — как находить ставки с перевесом',
  description:
    'Что такое value betting, как находить ставки с положительным expected value, сравнивать вероятности модели с линией букмекера и искать перевес.',
  alternates: {
    canonical: '/betting/value-betting',
  },
  openGraph: {
    title: 'Value Betting — как находить ставки с перевесом',
    description:
      'Гайд по value betting: implied probability, fair odds, edge, expected value и практический подход к поиску ставок с перевесом.',
    url: '/betting/value-betting',
  },
};

export default function ValueBettingPage() {
  const title = 'Что такое value betting и как находить ставки с перевесом';
  const description =
    'Разбираем value betting: как сравнивать цену букмекера с вашей оценкой вероятности, считать edge и понимать, есть ли у ставки положительное ожидание.';
  const url = 'https://quantbet.ru/betting/value-betting';

  return (
    <SeoPageLayout
      badge="VALUE BETTING / EDGE / EXPECTED VALUE"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Value Betting', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое value betting</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Value betting — это подход, при котором вы ищете ставки, где вероятность события по вашей оценке выше,
            чем подразумевает коэффициент букмекера.
          </p>
          <p>
            Если рынок даёт цену лучше, чем ваша fair price, такая ставка может иметь положительное математическое ожидание.
          </p>
          <p>
            Ключевая идея не в том, чтобы угадывать каждый матч, а в том, чтобы системно брать выгодную цену.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как понять, есть ли value</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Сначала переведите букмекерский коэффициент в implied probability.
          </p>
          <p>
            Затем сравните эту вероятность со своей модельной оценкой.
          </p>
          <p>
            Если ваша вероятность выше рыночной, а expected value положительный, ставка может считаться value bet.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что важно кроме value</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Важно учитывать маржу букмекера, размер банка, дисперсию и качество собственной модели.</p>
          <p>Даже ставка с перевесом может проиграть, поэтому value betting работает только на дистанции.</p>
          <p>Также полезно отслеживать CLV: если вы регулярно берёте линию лучше закрытия, это хороший сигнал качества оценки.</p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied probability
        </Link>
        {', '}
        <Link href="/betting/fair-odds" className="text-blue-400 hover:text-blue-300 transition-colors">
          Fair odds
        </Link>
        {', '}
        <Link href="/betting/closing-line-value" className="text-blue-400 hover:text-blue-300 transition-colors">
          Closing line value
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}
