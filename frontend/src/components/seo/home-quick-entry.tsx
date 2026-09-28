import Link from 'next/link';
import { ArrowRight } from 'lucide-react';

const focusLinks = [
  {
    href: '/predictions',
    kicker: 'Сегодня',
    title: 'Прогнозы',
    description: 'Актуальные футбольные матчи, вероятности модели, fair odds и value-сигналы.',
    meta: 'Матчи • вероятности • value',
  },
  {
    href: '/champions-league/predictions',
    kicker: 'Топ-лига',
    title: 'Лига Чемпионов',
    description: 'Матчи ЛЧ, модельные вероятности, движение линии и value-кандидаты.',
    meta: 'UCL • predictions • odds',
  },
  {
    href: '/features/value-bets',
    kicker: 'Метод',
    title: 'Value Bets',
    description: 'Как QuantBet сравнивает вероятность модели с рынком и ищет расхождения.',
    meta: 'Edge • fair odds • рынок',
  },
];

const toolLinks = [
  {
    href: '/tools/kelly-calculator',
    title: 'Kelly Calculator',
    description: 'Бесплатный калькулятор Kelly Criterion для расчёта размера ставки.',
  },
  {
    href: '/tools/value-bet-calculator',
    title: 'Value Bet Calculator',
    description: 'Бесплатная проверка value: вероятность модели против рыночного коэффициента.',
  },
  {
    href: '/tools/implied-probability-calculator',
    title: 'Implied Probability Calculator',
    description: 'Быстрый перевод коэффициента в implied probability и обратно.',
  },
];

export function HomeQuickEntry() {
  return (
    <section
      id="quick-entry"
      className="relative z-50 w-full overflow-hidden border-y border-white/[0.04] bg-[#030712] px-4 py-10 md:px-6 md:py-14"
    >
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_top,rgba(59,130,246,0.14)_0%,transparent_55%)]" />

      <div className="relative z-10 mx-auto max-w-7xl">
        <div className="mb-7 flex flex-col gap-5 md:mb-10 lg:flex-row lg:items-end lg:justify-between">
          <div className="max-w-3xl">
            <div className="mb-4 inline-flex items-center gap-2 rounded-full border border-cyan-500/20 bg-cyan-500/10 px-3 py-1.5 text-[10px] font-mono uppercase tracking-[0.2em] text-cyan-300 md:text-xs">
              <span className="h-2 w-2 rounded-full bg-cyan-400" />
              Быстрый вход
            </div>

            <h2 className="mb-4 text-2xl font-black tracking-tighter text-white sm:text-3xl md:text-5xl">
              Куда перейти с главной
            </h2>

            <p className="text-sm font-light leading-relaxed text-slate-400 sm:text-base md:text-lg">
              Самые важные разделы QuantBet собраны здесь: прогнозы, турниры, value bets и бесплатные калькуляторы.
              Это помогает быстро понять, где вы находитесь, и сразу перейти к нужной задаче.
            </p>
          </div>

          <Link
            href="/"
            className="inline-flex items-center justify-center gap-2 rounded-full border border-white/[0.08] bg-white/[0.03] px-5 py-3 text-sm font-bold text-slate-200 transition-colors hover:border-blue-500/30 hover:bg-white/[0.06]"
          >
            Главная QuantBet
            <ArrowRight size={16} />
          </Link>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 md:gap-5 xl:grid-cols-4">
          {focusLinks.map((item, index) => (
            <Link
              key={item.href}
              href={item.href}
              className={
                index === 0
                  ? 'group block rounded-[1.5rem] border border-blue-500/25 bg-blue-500/10 p-5 transition-all hover:border-blue-400/40 hover:bg-blue-500/15 md:p-6'
                  : 'group block rounded-[1.5rem] border border-white/[0.06] bg-white/[0.03] p-5 transition-all hover:border-blue-500/30 hover:bg-white/[0.05] md:p-6'
              }
            >
              <div className="mb-4 flex items-center justify-between gap-3">
                <span className="rounded-full border border-white/[0.06] bg-white/[0.05] px-3 py-1 text-[10px] font-mono uppercase tracking-[0.18em] text-cyan-300">
                  {item.kicker}
                </span>
                <ArrowRight
                  size={16}
                  className="text-slate-500 transition-all group-hover:translate-x-1 group-hover:text-blue-300"
                />
              </div>

              <h3 className="mb-3 text-xl font-black tracking-tight text-white md:text-2xl">{item.title}</h3>
              <p className="mb-4 text-sm font-light leading-relaxed text-slate-400">{item.description}</p>
              <div className="text-[10px] font-mono uppercase tracking-[0.18em] text-slate-500">{item.meta}</div>
            </Link>
          ))}
        </div>

        <div className="mt-5 grid grid-cols-1 gap-4 md:grid-cols-3 md:gap-5">
          {toolLinks.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              className="group block rounded-[1.5rem] border border-emerald-500/20 bg-emerald-500/10 p-5 transition-all hover:border-emerald-400/40 hover:bg-emerald-500/15 md:p-6"
            >
              <div className="mb-3 flex items-center justify-between gap-3">
                <span className="rounded-full border border-emerald-500/20 bg-emerald-500/10 px-3 py-1 text-[10px] font-mono uppercase tracking-[0.18em] text-emerald-300">
                  Free tool
                </span>
                <ArrowRight
                  size={16}
                  className="text-emerald-400/60 transition-all group-hover:translate-x-1 group-hover:text-emerald-300"
                />
              </div>

              <h3 className="mb-2 text-lg font-black tracking-tight text-white md:text-xl">{item.title}</h3>
              <p className="text-sm font-light leading-relaxed text-slate-400">{item.description}</p>
            </Link>
          ))}
        </div>
      </div>
    </section>
  );
}
