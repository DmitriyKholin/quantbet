import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Что такое value betting — гайд по ставкам с перевесом',
  description:
    'Подробный гайд: что такое value betting, как искать ставки с перевесом, как понимать value bets, edge, fair odds и implied probability.',
  alternates: {
    canonical: '/guides/what-is-value-betting',
  },
};

export default function WhatIsValueBettingGuidePage() {
  const title = 'Что такое value betting';
  const description =
    'Разбираем, что такое value betting простыми словами, как искать ставки с перевесом, зачем сравнивать коэффициенты букмекера с модельной вероятностью и почему value bets — это основа рационального подхода к ставкам.';
  const url = 'https://quantbet.ru/guides/what-is-value-betting';

  const faqItems = [
    {
      question: 'Что такое value betting простыми словами?',
      answer:
        'Value betting — это подход, при котором ставка делается только тогда, когда вероятность исхода по модели выше, чем вероятность, заложенная в коэффициенте букмекера.',
    },
    {
      question: 'Чем value bets отличаются от обычных прогнозов?',
      answer:
        'Обычный прогноз — это мнение о матче. Value bet — это ситуация, где коэффициент букмекера дает положительное математическое ожидание относительно модельной вероятности.',
    },
    {
      question: 'Почему value betting работает только на дистанции?',
      answer:
        'Потому что даже сильная ставка может проиграть в одном матче из-за дисперсии. Сила value betting проявляется в серии решений на длинной дистанции.',
    },
  ];

  return (
    <SeoPageLayout
      badge="GUIDE / VALUE BETTING / VALUE BETS"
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
          Value betting — это подход, при котором ставка делается только тогда, когда вероятность исхода по вашей модели выше, чем вероятность, заложенная в коэффициенте букмекера.
        </p>
        <p>
          Допустим, коэффициент 2.00 соответствует implied probability 50%. Если модель оценивает исход в 56%, то разница в 6 процентных пунктов и создает value.
        </p>
        <p>
          Поэтому value bets — это не «угадайка», а способ искать математически сильные входы.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Ключевые термины</h2>
        <div className="space-y-3 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p><strong className="text-white">Value bets</strong> — ставки с положительным математическим ожиданием.</p>
          <p><strong className="text-white">Implied probability</strong> — вероятность, зашитая в коэффициент букмекера.</p>
          <p><strong className="text-white">Fair odds</strong> — справедливый коэффициент по вашей модели.</p>
          <p><strong className="text-white">Edge</strong> — величина перевеса модели над рыночной ценой.</p>
          <p><strong className="text-white">CLV</strong> — показатель качества цены входа относительно closing line.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему value betting работает только на дистанции</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          Один отдельный матч не доказывает качество стратегии. Даже value bet может проиграть из-за дисперсии.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Именно поэтому value betting нужно сочетать с bankroll management, CLV tracking и backtesting.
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
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bet Scanner
        </Link>
        {', '}
        <Link href="/guides/implied-probability" className="text-blue-400 hover:text-blue-300 transition-colors">
          implied probability
        </Link>
        {', '}
        <Link href="/guides/betting-edge" className="text-blue-400 hover:text-blue-300 transition-colors">
          betting edge
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}