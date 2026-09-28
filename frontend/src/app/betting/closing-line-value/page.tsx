import type { Metadata } from 'next';
import Link from 'next/link';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { ArticleJsonLd, BreadcrumbsJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Closing Line Value (CLV) — что это и зачем отслеживать',
  description:
    'Что такое closing line value в ставках, как измерять CLV, почему это важный показатель качества вашей цены и как использовать его в betting analytics.',
  alternates: {
    canonical: '/betting/closing-line-value',
  },
  openGraph: {
    title: 'Closing Line Value (CLV) — что это и зачем отслеживать',
    description:
      'Гайд по CLV: как сравнивать вашу ставку с closing odds и оценивать качество решений на дистанции.',
    url: '/betting/closing-line-value',
  },
};

export default function ClosingLineValuePage() {
  const title = 'Closing line value (CLV): почему этот показатель важен в ставках';
  const description =
    'Разбираем, что такое CLV, как он связан с качеством вашей оценки, почему выигрыши сами по себе не показатель и зачем сравнивать свою цену с closing line.';
  const url = 'https://quantbet.ru/betting/closing-line-value';

  return (
    <SeoPageLayout
      badge="CLV / CLOSING ODDS / BETTING ANALYTICS"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Closing Line Value', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое CLV</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Closing line value — это разница между коэффициентом, по которому вы поставили, и коэффициентом закрытия рынка.
          </p>
          <p>
            Если вы регулярно берёте цену лучше closing line, это часто говорит о том, что ваши решения имеют качество.
          </p>
          <p>
            Поэтому CLV используют как один из ключевых ориентиров в betting analytics.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему CLV важнее краткосрочных результатов</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Отдельные выигрыши и проигрыши сильно зависят от дисперсии.
          </p>
          <p>
            CLV лучше показывает, удаётся ли вам системно находить цену раньше рынка или лучше рынка.
          </p>
          <p>
            Если у вас хороший CLV на длинной дистанции, это обычно сильнее говорит о качестве стратегии, чем несколько удачных недель.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как CLV связан с value betting</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Value betting строится на поиске цены выше вашей fair price.
          </p>
          <p>
            Если рынок со временем смещается в вашу сторону, это подтверждает, что ставка была сделана по сильной цене.
          </p>
          <p>
            Поэтому CLV часто используют как практическую проверку того, что подход к оценке вероятностей действительно работает.
          </p>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/betting/value-betting" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value betting
        </Link>
        {', '}
        <Link href="/betting/fair-odds" className="text-blue-400 hover:text-blue-300 transition-colors">
          Fair odds
        </Link>
        {', '}
        <Link href="/betting/implied-probability-calculator" className="text-blue-400 hover:text-blue-300 transition-colors">
          Implied probability
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}
