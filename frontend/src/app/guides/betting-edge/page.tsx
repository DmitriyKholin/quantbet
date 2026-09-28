import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Betting Edge — как считать перевес в коэффициенте',
  description:
    'Гайд по betting edge: как считать перевес в коэффициенте букмекера, как связаны edge, implied probability, fair odds и value bets.',
  alternates: {
    canonical: '/guides/betting-edge',
  },
};

export default function BettingEdgeGuidePage() {
  const title = 'Как считать betting edge';
  const description =
    'Betting edge — это перевес модели над рыночной ценой. В этом гайде разбираем, что такое edge, как он связан с implied probability и fair odds, и почему edge — основа value betting.';
  const url = 'https://quantbet.ru/guides/betting-edge';

  const faqItems = [
    {
      question: 'Что такое betting edge?',
      answer:
        'Betting edge — это разница между вероятностью по модели и implied probability букмекера.',
    },
    {
      question: 'Когда edge считается положительным?',
      answer:
        'Когда вероятность по модели выше, чем вероятность, заложенная в коэффициенте букмекера.',
    },
    {
      question: 'Почему edge сам по себе не гарантирует ставку?',
      answer:
        'Потому что кроме edge важно учитывать риск, uncertainty, confidence, составы и общий контекст матча.',
    },
  ];

  return (
    <SeoPageLayout
      badge="GUIDE / EDGE / FAIR ODDS / VALUE BETS"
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
          Betting edge — это разница между вероятностью по модели и implied probability букмекера.
        </p>
        <p>
          Если модель дает 56%, а коэффициент букмекера подразумевает 50%, edge составляет +6 п.п.
        </p>
        <p>
          Именно положительный edge делает ставку кандидатом в value bet.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему edge важен</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>Edge позволяет отделять сильные ставки от просто «интересных» матчей.</p>
          <p>Через edge строится value betting logic.</p>
          <p>Edge помогает сопоставлять fair odds и рыночный коэффициент объективно.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Edge сам по себе не гарантирует вход</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          В QuantBet edge — это только первый слой. Затем включаются uncertainty, confidence, injuries risk и AI context.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Поэтому не каждый формальный edge автоматически превращается в ставку.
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
        <Link href="/guides/implied-probability" className="text-blue-400 hover:text-blue-300 transition-colors">
          implied probability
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