import Link from 'next/link';
import { JsonLd } from '@/components/seo/json-ld';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

type LinkItem = {
  href: string;
  label: string;
  description: string;
};

type Props = {
  badge: string;
  title: string;
  description: string;
  canonical: string;
  links?: LinkItem[];
  faq?: { question: string; answer: string }[];
};

export function TournamentSeoPage({ badge, title, description, canonical, links = [], faq = [] }: Props) {
  return (
    <SeoPageLayout badge={badge} title={title} description={description}>
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'WebPage',
          name: title,
          description,
          url: `https://quantbet.ru${canonical}`,
          publisher: {
            '@type': 'Organization',
            name: 'QuantBet',
            url: 'https://quantbet.ru',
          },
        }}
      />

      {faq.length > 0 && (
        <JsonLd
          data={{
            '@context': 'https://schema.org',
            '@type': 'FAQPage',
            mainEntity: faq.map((item) => ({
              '@type': 'Question',
              name: item.question,
              acceptedAnswer: {
                '@type': 'Answer',
                text: item.answer,
              },
            })),
          }}
        />
      )}

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Автоматический SEO-раздел QuantBet</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          Эта страница обновляется вместе с модельными прогнозами, коэффициентами, value-сигналами и линией рынка. Цель раздела —
          собрать матчи, команды и аналитические страницы в одном месте для пользователей и поисковых систем.
        </p>
      </section>

      {links.length > 0 && (
        <section className="grid md:grid-cols-2 gap-4 md:gap-6">
          {links.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="block glass rounded-[1.5rem] p-6 border border-white/[0.05] hover:border-blue-500/30 hover:bg-white/[0.04] transition-all"
            >
              <h3 className="text-xl font-black text-white mb-2">{item.label}</h3>
              <p className="text-slate-400 font-light leading-relaxed">{item.description}</p>
            </Link>
          ))}
        </section>
      )}

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как использовать данные</h2>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg">
          QuantBet сравнивает вероятность модели со справедливым коэффициентом и рыночной ценой. Если модельная вероятность
          выше вероятности, заложенной в коэффициент, появляется потенциальный value-сигнал. Это не гарантия исхода, а
          математический ориентир для анализа.
        </p>
      </section>

      {faq.length > 0 && (
        <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
          <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ</h2>
          <div className="space-y-4">
            {faq.map((item) => (
              <div key={item.question} className="rounded-2xl bg-white/[0.02] border border-white/[0.05] p-5">
                <h3 className="text-lg font-black text-white mb-2">{item.question}</h3>
                <p className="text-slate-400 font-light leading-relaxed">{item.answer}</p>
              </div>
            ))}
          </div>
        </section>
      )}
    </SeoPageLayout>
  );
}
