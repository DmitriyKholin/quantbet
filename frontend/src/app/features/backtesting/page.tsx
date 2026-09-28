import type { Metadata } from 'next';
import Link from 'next/link';
import { TrendingUp, LineChart, CheckCircle2, BarChart3 } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Backtesting — историческая проверка betting strategy, ROI и drawdown',
  description:
    'Backtesting в QuantBet помогает проверять betting strategy на исторических данных: анализировать ROI, PnL, drawdown, equity curve, средний сайз и поведение стратегии на дистанции.',
  alternates: {
    canonical: '/features/backtesting',
  },
  openGraph: {
    title: 'Backtesting — историческая проверка betting strategy, ROI и drawdown',
    description:
      'Проверяйте betting strategy на исторической выборке: backtesting, ROI, drawdown, equity curve.',
    url: '/features/backtesting',
  },
};

export default function BacktestingFeaturePage() {
  return (
    <SeoPageLayout
      badge="BACKTESTING / ROI / EQUITY / DRAWDOWN"
      title="Backtesting betting strategy на исторических данных"
      description="Backtesting позволяет проверить, как вела бы себя стратегия value betting на дистанции. Это важный модуль для оценки ROI, total profit, drawdown, equity curve и устойчивости betting analytics подхода."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое backtesting</h2>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light mb-4">
          <strong className="text-white">Backtesting</strong> — это историческая симуляция стратегии на уже завершенных матчах.
          Вместо абстрактной идеи «система хорошая», вы получаете проверку на реальной последовательности сигналов.
        </p>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light">
          Для betting analytics это критично: важно понимать не только наличие edge, но и то, как стратегия переживает дисперсию, просадки и разные режимы рынка.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">ROI</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Показывает, сколько стратегия зарабатывала относительно общего объема ставок.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <LineChart className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Equity Curve</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Позволяет увидеть, как рос или снижался капитал на дистанции.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <BarChart3 className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Drawdown</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Измеряет глубину просадки и устойчивость стратегии под нагрузкой.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Зачем нужен backtesting в value betting</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Value betting на бумаге может выглядеть отлично, но реальная стратегия должна выдерживать дисперсию.
          </p>
          <p>
            Backtest показывает, как стратегия behaved historically: какой был ROI, насколько глубокой была просадка, как часто случались стрики и какой был средний размер ставки.
          </p>
          <p>
            Это делает модуль backtesting обязательным для тех, кто относится к ставкам как к data-driven decision process.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Какие метрики показывает QuantBet Backtest Engine</h2>
        <div className="grid md:grid-cols-2 gap-4 md:gap-6">
          {[
            'ROI стратегии на исторической выборке.',
            'Total profit и суммарный PnL.',
            'Win rate по выборке матчей.',
            'Average stake и влияние bankroll settings.',
            'Equity curve для оценки динамики капитала.',
            'Drawdown curve для оценки риска просадки.',
          ].map((item) => (
            <div key={item} className="flex items-start gap-3 bg-white/[0.02] rounded-xl p-4 border border-white/[0.05]">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0 mt-0.5" />
              <span className="text-slate-300 font-light leading-relaxed">{item}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: betting strategy backtesting</h2>
        <div className="space-y-5">
          <div>
            <h3 className="text-xl font-black text-white mb-2">Backtesting гарантирует будущую прибыль?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Нет. Он показывает, как стратегия вела себя на исторических данных, но не обещает будущий результат.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Почему drawdown так важен?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Потому что стратегия может иметь хороший ROI, но слишком тяжелые просадки для реального банкролл-менеджмента.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Что важнее: ROI или equity curve?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Их нужно смотреть вместе. ROI показывает эффективность, а equity curve и drawdown показывают стабильность.
            </p>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20 text-center">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Нужен backtesting для betting strategy?</h2>
        <p className="text-slate-300 font-light leading-relaxed max-w-3xl mx-auto mb-8">
          QuantBet сочетает исторический backtesting, value betting, AI risk filtering и CLV tracking в одном betting analytics терминале.
        </p>
        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <Link href="/register" className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-8 py-4 rounded-2xl transition-all">
            Попробовать сервис
          </Link>
          <Link href="/pricing" className="glass hover:bg-white/[0.05] text-white font-bold px-8 py-4 rounded-2xl transition-all">
            Тарифы
          </Link>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/features/clv-tracking" className="text-blue-400 hover:text-blue-300 transition-colors">
          CLV Tracking
        </Link>
        {', '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bets
        </Link>
        {', '}
        <Link href="/features/bankroll-management" className="text-blue-400 hover:text-blue-300 transition-colors">
          Bankroll Management
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}