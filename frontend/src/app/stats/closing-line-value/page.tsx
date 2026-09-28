import type { Metadata } from 'next';
import Link from 'next/link';
import { BarChart3, LineChart, ShieldCheck } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { JsonLd } from '@/components/seo/json-ld';

export const metadata: Metadata = {
  title: 'Closing Line Value stats — CLV статистика и объяснение',
  description:
    'Публичная SEO-страница о Closing Line Value: что такое CLV, как считать, почему это важная метрика качества модели и движения линии.',
  alternates: {
    canonical: '/stats/closing-line-value',
  },
  openGraph: {
    title: 'Closing Line Value stats — CLV статистика и объяснение',
    description:
      'Разбор CLV: taken odds, closing odds, формула, интерпретация и связь с качеством прогнозной модели.',
    url: '/stats/closing-line-value',
  },
};

export default function ClosingLineValueStatsPage() {
  return (
    <SeoPageLayout
      badge="STATS / CLOSING LINE VALUE"
      title="Closing Line Value stats"
      description="CLV показывает, насколько взятая цена была лучше или хуже финального рыночного коэффициента перед началом матча."
    >
      <JsonLd
        data={{
          '@context': 'https://schema.org',
          '@type': 'Article',
          headline: 'Closing Line Value stats',
          description: 'Что такое CLV и почему он важен для оценки качества модели.',
          author: {
            '@type': 'Organization',
            name: 'QuantBet',
          },
        }}
      />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Формула CLV</h2>
        <div className="rounded-3xl border border-white/[0.05] bg-[#0a0f1a] p-6 text-2xl md:text-3xl font-black text-white">
          CLV% = Taken Odds / Closing Odds - 1
        </div>
        <p className="text-slate-300 font-light leading-relaxed text-base md:text-lg mt-5">
          Если вы взяли коэффициент 2.10, а рынок закрылся на 1.95, CLV положительный. Это значит, что цена, которую вы получили, была лучше финальной рыночной оценки.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <LineChart className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Метрика процесса</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            CLV оценивает качество цены, а не результат конкретного матча.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <BarChart3 className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Сигнал модели</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Регулярный положительный CLV может говорить, что модель опережает рынок.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <ShieldCheck className="text-orange-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Не гарантия прибыли</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Даже хороший CLV не отменяет дисперсию, риск и ошибки в оценке вероятностей.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему CLV важен для QuantBet</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            В футбольной аналитике результат одного матча слишком шумный. Команда может создать высокий xG и проиграть, фаворит может получить раннюю красную карточку, а value-исход может не зайти из-за дисперсии.
          </p>
          <p>
            Поэтому мы смотрим на CLV как на метрику качества процесса: удалось ли модели находить цены, которые рынок позже переоценивал в нашу сторону.
          </p>
          <p>
            Внутри продукта QuantBet CLV используется вместе с ROI, drawdown, hit rate, edge и исторической валидацией модели.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Полезно также</h2>
        <div className="flex flex-wrap gap-3">
          <Link href="/glossary/closing-line-value" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            CLV glossary
          </Link>
          <Link href="/guides/closing-line-value" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Guide по CLV
          </Link>
          <Link href="/features/clv-tracking" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            CLV tracking
          </Link>
        </div>
      </section>
    </SeoPageLayout>
  );
}
