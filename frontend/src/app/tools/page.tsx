import type { Metadata } from 'next';
import Link from 'next/link';
import { Calculator, Percent, Scale, Sigma, TrendingUp } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { BreadcrumbsJsonLd, ArticleJsonLd } from '@/components/seo/structured-data';

export const metadata: Metadata = {
  title: 'Инструменты для анализа ставок — калькуляторы вероятностей, value и коэффициентов',
  description:
    'Публичные инструменты QuantBet для анализа ставок: расчет скрытой вероятности, value, критерия Келли и базовая работа с букмекерскими коэффициентами.',
  alternates: {
    canonical: '/tools',
  },
  openGraph: {
    title: 'Инструменты для анализа ставок — QuantBet',
    description:
      'Калькуляторы и справочные инструменты для анализа коэффициентов, вероятностей, value-ситуаций и математического перевеса в ставках.',
    url: '/tools',
  },
};

const tools = [
  {
    href: '/tools/implied-probability-calculator',
    title: 'Калькулятор скрытой вероятности',
    description:
      'Переведите букмекерский коэффициент в вероятность и оцените, какую цену рынок закладывает в исход матча.',
    icon: <Percent size={20} className="text-blue-400" />,
  },
  {
    href: '/tools/value-bet-calculator',
    title: 'Калькулятор value-ставки',
    description:
      'Сравните свою оценку вероятности с коэффициентом букмекера и проверьте, есть ли положительное математическое ожидание.',
    icon: <Sigma size={20} className="text-emerald-400" />,
  },
  {
    href: '/tools/kelly-calculator',
    title: 'Калькулятор критерия Келли',
    description:
      'Оцените разумный размер ставки от банка с учетом вероятности модели, коэффициента и выбранной доли Келли.',
    icon: <TrendingUp size={20} className="text-orange-400" />,
  },
  {
    href: '/betting/odds-analysis',
    title: 'Разбор коэффициентов',
    description:
      'Понятное объяснение связи между вероятностью, маржой букмекера, справедливым коэффициентом и поиском перевеса.',
    icon: <Scale size={20} className="text-cyan-400" />,
  },
];

const relatedPages = [
  {
    href: '/predictions',
    title: 'Прогнозы на футбол',
    description:
      'Матчи, модельные вероятности, аналитика и сигналы QuantBet по футбольным событиям.',
  },
  {
    href: '/champions-league/predictions',
    title: 'Прогнозы на Лигу чемпионов',
    description:
      'Модельная оценка матчей Лиги чемпионов, fair odds и потенциальные value-сценарии.',
  },
];

const guideLinks = [
  { href: '/guides/what-is-value-betting', label: 'Что такое value betting' },
  { href: '/guides/implied-probability', label: 'Скрытая вероятность' },
  { href: '/guides/betting-edge', label: 'Математический перевес' },
  { href: '/betting/fair-odds', label: 'Справедливые коэффициенты' },
  { href: '/betting/closing-line-value', label: 'Closing Line Value' },
];

export default function ToolsHubPage() {
  const title = 'Инструменты для анализа ставок';
  const description =
    'Калькуляторы QuantBet помогают быстро перевести коэффициент в вероятность, проверить value, оценить размер ставки и лучше понять математическую сторону футбольного беттинга.';
  const url = 'https://quantbet.ru/tools';

  return (
    <SeoPageLayout
      badge="ИНСТРУМЕНТЫ / КАЛЬКУЛЯТОРЫ / АНАЛИЗ КОЭФФИЦИЕНТОВ"
      title={title}
      description={description}
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Инструменты для анализа ставок', url },
        ]}
      />
      <ArticleJsonLd title={title} description={description} url={url} />

      <section className="grid gap-4 md:grid-cols-2 xl:grid-cols-4 md:gap-6">
        {tools.map((tool) => (
          <Link
            key={tool.href}
            href={tool.href}
            className="group glass rounded-[1.5rem] border border-white/[0.05] p-6 transition-all hover:border-blue-500/20 hover:bg-white/[0.04]"
          >
            <div className="mb-4 flex items-center gap-3">
              <div className="rounded-2xl border border-white/[0.05] bg-white/[0.03] p-3">
                {tool.icon}
              </div>
              <h2 className="text-lg font-black text-white transition-colors group-hover:text-blue-300">
                {tool.title}
              </h2>
            </div>
            <p className="text-sm font-light leading-relaxed text-slate-400 md:text-base">
              {tool.description}
            </p>
          </Link>
        ))}
      </section>

      <section className="glass rounded-[2rem] border border-white/[0.05] p-6 md:p-8">
        <div className="flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-3xl">
            <div className="mb-4 inline-flex items-center gap-3 rounded-full border border-blue-500/20 bg-blue-500/10 px-4 py-2 text-sm font-bold text-blue-300">
              <Calculator size={16} />
              Быстрый расчет перед анализом матча
            </div>
            <h2 className="text-2xl font-black text-white md:text-3xl">
              Калькуляторы для проверки вероятности, value и размера ставки
            </h2>
            <p className="mt-4 text-base font-light leading-relaxed text-slate-300 md:text-lg">
              Эти инструменты помогают разобрать коэффициент на понятные математические части:
              скрытую вероятность, справедливую цену, ожидаемую доходность и допустимый риск.
              Для глубокого анализа матчей используйте прогнозы QuantBet и турнирные страницы.
            </p>
          </div>

          <div className="grid min-w-0 grid-cols-2 gap-3 sm:min-w-[320px]">
            <Link
              href="/predictions"
              className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-4 transition-all hover:border-blue-500/30 hover:bg-blue-500/10"
            >
              <div className="text-xs font-bold uppercase tracking-[0.2em] text-slate-500">
                Матчи
              </div>
              <div className="mt-2 text-sm font-black text-white">Прогнозы</div>
            </Link>
            <Link
              href="/champions-league/predictions"
              className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-4 transition-all hover:border-blue-500/30 hover:bg-blue-500/10"
            >
              <div className="text-xs font-bold uppercase tracking-[0.2em] text-slate-500">
                Турнир
              </div>
              <div className="mt-2 text-sm font-black text-white">Лига чемпионов</div>
            </Link>
            <Link
              href="/betting/value-betting"
              className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-4 transition-all hover:border-blue-500/30 hover:bg-blue-500/10"
            >
              <div className="text-xs font-bold uppercase tracking-[0.2em] text-slate-500">
                Гайд
              </div>
              <div className="mt-2 text-sm font-black text-white">Value betting</div>
            </Link>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] border border-blue-500/20 p-6 md:p-8">
        <div className="mb-6 flex items-center gap-3">
          <div className="rounded-2xl border border-blue-500/20 bg-blue-500/10 p-3">
            <Calculator size={22} className="text-blue-400" />
          </div>
          <div>
            <h2 className="text-2xl font-black text-white md:text-3xl">
              Как использовать инструменты QuantBet
            </h2>
            <p className="mt-1 text-sm text-slate-500">
              От простого расчета коэффициента — к полноценному анализу матча.
            </p>
          </div>
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-5">
            <div className="mb-3 text-sm font-black uppercase tracking-[0.2em] text-blue-300">
              01
            </div>
            <h3 className="text-lg font-black text-white">Переведите коэффициент</h3>
            <p className="mt-3 text-sm font-light leading-relaxed text-slate-400">
              Сначала посмотрите, какую вероятность подразумевает букмекерская цена.
              Это базовая точка для сравнения с собственной или модельной оценкой.
            </p>
          </div>

          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-5">
            <div className="mb-3 text-sm font-black uppercase tracking-[0.2em] text-emerald-300">
              02
            </div>
            <h3 className="text-lg font-black text-white">Проверьте перевес</h3>
            <p className="mt-3 text-sm font-light leading-relaxed text-slate-400">
              Если вероятность модели выше рыночной, появляется потенциальное value.
              Важно учитывать маржу, лимиты, новости и контекст конкретного матча.
            </p>
          </div>

          <div className="rounded-2xl border border-white/[0.06] bg-white/[0.03] p-5">
            <div className="mb-3 text-sm font-black uppercase tracking-[0.2em] text-orange-300">
              03
            </div>
            <h3 className="text-lg font-black text-white">Оцените риск</h3>
            <p className="mt-3 text-sm font-light leading-relaxed text-slate-400">
              Даже при положительном ожидании важен размер ставки. Критерий Келли
              помогает не перегружать банк и контролировать просадку.
            </p>
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {relatedPages.map((page) => (
          <Link
            key={page.href}
            href={page.href}
            className="glass group rounded-[1.5rem] border border-white/[0.05] p-6 transition-all hover:border-blue-500/20 hover:bg-blue-500/10"
          >
            <div className="mb-3 text-xs font-black uppercase tracking-[0.22em] text-blue-300">
              Связанный раздел
            </div>
            <h2 className="text-xl font-black text-white transition-colors group-hover:text-blue-300">
              {page.title}
            </h2>
            <p className="mt-3 text-sm font-light leading-relaxed text-slate-400">
              {page.description}
            </p>
          </Link>
        ))}
      </section>

      <section className="glass rounded-[2rem] border border-white/[0.05] p-6 md:p-8">
        <h2 className="mb-5 text-2xl font-black text-white md:text-3xl">
          Полезные материалы по теме
        </h2>
        <div className="flex flex-wrap gap-3">
          {guideLinks.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className="rounded-full border border-blue-500/20 bg-blue-500/10 px-4 py-2 text-sm font-bold text-blue-300 transition-all hover:border-blue-400/40 hover:bg-blue-500/20 hover:text-white"
            >
              {link.label}
            </Link>
          ))}
        </div>
      </section>
    </SeoPageLayout>
  );
}
