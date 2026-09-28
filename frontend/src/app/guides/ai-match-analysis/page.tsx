import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'AI анализ матча — как AI оценивает риск ставки',
  description:
    'Гайд по AI анализу матча: как AI учитывает uncertainty, confidence, injuries risk, news context и помогает фильтровать ставки даже при наличии edge.',
  alternates: {
    canonical: '/guides/ai-match-analysis',
  },
};

export default function AiMatchAnalysisGuidePage() {
  const title = 'Как AI анализирует матч перед ставкой';
  const description =
    'В этом гайде объясняем, как работает AI-анализ матча: что такое uncertainty, confidence, injuries risk и почему AI помогает фильтровать плохие входы даже при наличии value betting сигнала.';
  const url = 'https://quantbet.ru/guides/ai-match-analysis';

  const faqItems = [
    {
      question: 'AI заменяет модель вероятностей?',
      answer:
        'Нет. AI работает как слой контекста и risk management поверх вероятностной и ML-модели.',
    },
    {
      question: 'Что показывает uncertainty?',
      answer:
        'Uncertainty показывает уровень хаоса и нестабильности матча перед стартом.',
    },
    {
      question: 'Зачем нужен confidence?',
      answer:
        'Confidence показывает, насколько AI уверен в своей контекстной интерпретации матча и качестве сводки.',
    },
  ];

  return (
    <SeoPageLayout
      badge="GUIDE / AI ANALYSIS / MATCH CONTEXT"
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
          AI анализ матча в QuantBet не заменяет модель вероятностей, а дополняет её контекстом.
        </p>
        <p>
          AI оценивает новости, травмы, мотивацию, confirmed lineups и общую стабильность матча.
        </p>
        <p>
          Это помогает понять, можно ли доверять найденному edge или сигнал лучше снизить / пропустить.
        </p>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Главные метрики</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p><strong className="text-white">Confidence</strong> — уверенность AI в контекстной сводке.</p>
          <p><strong className="text-white">Uncertainty</strong> — индекс хаоса матча.</p>
          <p><strong className="text-white">Injuries Risk</strong> — оценка влияния кадровых проблем.</p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему это важно</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mb-4">
          На футбольном рынке матч может выглядеть хорошо по цифрам, но новости и составы способны резко ухудшить качество входа.
        </p>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          AI betting analysis помогает не торговать матч в слепую и делает betting analytics более практичным.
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
        <Link href="/features/ai-match-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          AI Match Analysis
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