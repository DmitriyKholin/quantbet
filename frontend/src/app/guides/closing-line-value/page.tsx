import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Что такое Closing Line Value (CLV) — гайд по CLV в ставках',
  description:
    'Подробно объясняем, что такое CLV, closing line value, positive CLV и почему tracking closing line value важен для оценки качества ставки.',
  alternates: {
    canonical: '/guides/closing-line-value',
  },
};

export default function ClosingLineValueGuidePage() {
  const title = 'Что такое Closing Line Value (CLV)';
  const description =
    'CLV — это один из главных индикаторов качества входа в рынок. В этом гайде разбираем, как работает closing line value, что значит positive CLV и почему CLV часто важнее, чем краткосрочный winrate.';
  const url = 'https://quantbet.ru/guides/closing-line-value';

  const faqItems = [
    {
      question: 'Что такое CLV в ставках?',
      answer:
        'CLV — это разница между коэффициентом входа и коэффициентом закрытия линии перед началом матча.',
    },
    {
      question: 'Что значит positive CLV?',
      answer:
        'Positive CLV означает, что ставка была сделана по более выгодному коэффициенту, чем closing line.',
    },
    {
      question: 'Почему CLV важнее краткосрочного winrate?',
      answer:
        'Потому что CLV показывает качество цены входа, а winrate на короткой дистанции может сильно искажаться дисперсией.',
    },
  ];

  return (
    <SeoPageLayout
      badge="GUIDE / CLV / CLOSING LINE VALUE"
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
          Closing Line Value — это разница между коэффициентом, по которому вы поставили, и коэффициентом закрытия линии перед началом матча.
        </p>
        <p>
          Если вы входите по цене лучше closing line, это обычно означает хорошее качество решения.
        </p>
        <p>
          Поэтому tracking closing line value используется как показатель силы betting strategy.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что значит positive CLV</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          Positive CLV означает, что вы поставили по лучшему коэффициенту, чем был у closing line.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          На дистанции это важный сигнал, что вы системно выигрываете у рынка по цене входа.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему CLV важен</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>CLV помогает оценивать качество решения даже на шумной дистанции.</p>
          <p>CLV полезен для аудита value betting strategy.</p>
          <p>CLV показывает, действительно ли вы находите сильные цены, а не просто ловите удачу.</p>
        </div>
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
        <Link href="/features/clv-tracking" className="text-blue-400 hover:text-blue-300 transition-colors">
          CLV Tracker
        </Link>
        {', '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bets
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}