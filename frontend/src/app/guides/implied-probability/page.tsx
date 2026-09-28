import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Implied Probability — как считать вероятность из коэффициента',
  description:
    'Гайд по implied probability: как перевести коэффициент букмекера в вероятность, как сравнивать market odds и fair odds, и зачем это нужно для value betting.',
  alternates: {
    canonical: '/guides/implied-probability',
  },
};

export default function ImpliedProbabilityGuidePage() {
  const title = 'Что такое implied probability';
  const description =
    'Implied probability — это вероятность, которую букмекер закладывает в коэффициент. Понимание implied probability необходимо для расчета edge, поиска value bets и сравнения fair odds с рыночной линией.';
  const url = 'https://quantbet.ru/guides/implied-probability';

  const faqItems = [
    {
      question: 'Как считается implied probability?',
      answer:
        'Implied probability рассчитывается по формуле 1 / odds. Например, коэффициент 2.00 соответствует вероятности 50%.',
    },
    {
      question: 'Зачем считать implied probability?',
      answer:
        'Чтобы понять, какую вероятность подразумевает букмекерский коэффициент, и сравнить её с оценкой вашей модели.',
    },
    {
      question: 'Как implied probability связана с value betting?',
      answer:
        'Value bet возникает тогда, когда вероятность по модели выше, чем implied probability букмекера.',
    },
  ];

  return (
    <SeoPageLayout
      badge="GUIDE / IMPLIED PROBABILITY / FAIR ODDS"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Гайды', url: 'https://quantbet.ru/faq' },
          { name: title, url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />
      <FAQJsonLd items={faqItems} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05] text-slate-300 font-light leading-relaxed text-base md:text-lg space-y-4">
        <p>
          Implied probability считается по простой формуле: <strong className="text-white">1 / odds</strong>.
        </p>
        <p>
          Например, коэффициент 2.00 означает implied probability 50%, коэффициент 1.80 — примерно 55.56%.
        </p>
        <p>
          Это базовый элемент для betting analytics, так как позволяет сравнить мнение рынка и оценку модели.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Зачем считать implied probability</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Чтобы понимать, какую вероятность подразумевает коэффициент букмекера.</p>
          <p>Чтобы сравнивать рыночную цену с модельной вероятностью.</p>
          <p>Чтобы находить betting edge и value bets.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Implied probability и fair odds</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          Если implied probability букмекера ниже, чем вероятность по вашей модели, появляется потенциальный value bet.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Именно через это сравнение строятся edge calculation, fair odds analysis и value betting strategy.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ</h2>
        <div className="space-y-5">
          {faqItems.map((item) => (
            <div key={item.question}>
              <h3 className="text-xl font-black text-white mb-2">{item.question}</h3>
              <p className="text-slate-400 font-light leading-relaxed">{item.answer}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/guides/betting-edge" className="text-blue-400 hover:text-blue-300 transition-colors">
          betting edge
        </Link>
        {', '}
        <Link href="/guides/what-is-value-betting" className="text-blue-400 hover:text-blue-300 transition-colors">
          value betting
        </Link>
        {', '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bet Scanner
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}