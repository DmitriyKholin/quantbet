import type { Metadata } from 'next';
import Link from 'next/link';
import { CheckCircle2, Target, TrendingUp, LineChart } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'CLV Tracker — Closing Line Value для ставок на спорт',
  description:
    'CLV Tracker от QuantBet помогает отслеживать closing line value, оценивать качество входа в рынок, измерять positive CLV и анализировать эффективность ставок на дистанции.',
  alternates: {
    canonical: '/features/clv-tracking',
  },
  openGraph: {
    title: 'CLV Tracker — Closing Line Value для ставок на спорт',
    description:
      'Отслеживайте CLV, positive CLV, closing line value и качество цены входа в одном betting analytics сервисе.',
    url: '/features/clv-tracking',
  },
};

export default function ClvTrackingFeaturePage() {
  return (
    <SeoPageLayout
      badge="CLV / CLOSING LINE VALUE / EDGE AUDIT"
      title="CLV Tracker для оценки closing line value"
      description="Closing Line Value — один из главных показателей качества ставок на дистанции. Здесь мы объясняем, зачем нужен CLV tracker, как измеряется positive CLV, почему CLV часто важнее единичного winrate и как это используется в QuantBet."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое CLV в ставках</h2>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light mb-4">
          <strong className="text-white">CLV (Closing Line Value)</strong> — это разница между коэффициентом, по которому вы вошли в рынок,
          и коэффициентом закрытия линии перед стартом матча. Если вы системно получаете цену лучше, чем closing line,
          это говорит о качественном выборе точки входа.
        </p>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light">
          Поэтому <strong className="text-white">CLV tracker</strong> — это не косметическая метрика, а один из самых полезных инструментов
          в sports betting analytics и value betting.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Target className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Tracking closing line value</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Система фиксирует коэффициент входа и сравнивает его с closing line.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Positive CLV</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Плюсовой CLV говорит о том, что вы входили в рынок по более сильной цене, чем финальная линия.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <LineChart className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Аудит дистанции</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            CLV помогает оценивать качество решений даже в коротких отрезках с шумным PnL.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему CLV часто важнее winrate</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Winrate может быть обманчивым на короткой дистанции. Можно выигрывать при плохих входах и проигрывать при хороших.
          </p>
          <p>
            А вот <strong className="text-white">closing line value</strong> показывает качество самой цены. Если вы регулярно бьете closing line,
            это обычно лучше коррелирует с сильной стратегией, чем просто процент захода.
          </p>
          <p>
            Именно поэтому в профессиональной betting analytics среде tracking closing line value считается обязательной практикой.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Что делает CLV tracker в QuantBet</h2>
        <div className="grid md:grid-cols-2 gap-4 md:gap-6">
          {[
            'Сохраняет коэффициент в момент входа.',
            'Подтягивает closing line и рассчитывает CLV%.',
            'Показывает average CLV и долю positive CLV.',
            'Позволяет смотреть CLV history по истории ставок.',
            'Помогает сопоставлять CLV, PnL, ROI и качество решений.',
            'Дает объективный аудит value betting стратегии.',
          ].map((item) => (
            <div key={item} className="flex items-start gap-3 bg-white/[0.02] rounded-xl p-4 border border-white/[0.05]">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0 mt-0.5" />
              <span className="text-slate-300 font-light leading-relaxed">{item}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: closing line value и CLV tracking</h2>
        <div className="space-y-5">
          <div>
            <h3 className="text-xl font-black text-white mb-2">Что значит positive CLV?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Это значит, что ваш коэффициент был лучше closing line, то есть вы вошли по более выгодной цене.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Можно ли быть в плюсе по CLV и в минусе по PnL?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Да, на короткой дистанции такое возможно из-за дисперсии. Именно поэтому CLV полезен как метрика качества решений.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Зачем нужен CLV tracker в value betting?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Он подтверждает, что стратегия действительно находит хорошую цену, а не просто попадает в удачные серии.
            </p>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20 text-center">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Нужен системный CLV tracking?</h2>
        <p className="text-slate-300 font-light leading-relaxed max-w-3xl mx-auto mb-8">
          QuantBet объединяет CLV tracker, value bet scanner, AI match analysis и backtest engine в одном аналитическом терминале.
        </p>
        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <Link href="/register" className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-8 py-4 rounded-2xl transition-all">
            Попробовать QuantBet
          </Link>
          <Link href="/pricing" className="glass hover:bg-white/[0.05] text-white font-bold px-8 py-4 rounded-2xl transition-all">
            Тарифы
          </Link>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/features/value-bets" className="text-blue-400 hover:text-blue-300 transition-colors">
          Value Bets
        </Link>
        {', '}
        <Link href="/features/backtesting" className="text-blue-400 hover:text-blue-300 transition-colors">
          Backtesting
        </Link>
        {', '}
        <Link href="/guides/closing-line-value" className="text-blue-400 hover:text-blue-300 transition-colors">
          что такое CLV
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}