import type { Metadata } from 'next';
import Link from 'next/link';
import { CheckCircle2, Target, BrainCircuit, TrendingUp, ShieldCheck } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Value Bet Scanner — поиск value bets и ставок с перевесом',
  description:
    'Value Bet Scanner от QuantBet помогает находить value bets, оценивать перевес в коэффициентах букмекеров, сравнивать implied probability и fair odds, а также принимать решения на базе AI и модели вероятностей.',
  alternates: {
    canonical: '/features/value-bets',
  },
  openGraph: {
    title: 'Value Bet Scanner — поиск value bets и ставок с перевесом',
    description:
      'Поиск value bets, fair odds, implied probability и edge calculation в одном betting analytics сервисе.',
    url: '/features/value-bets',
  },
};

export default function ValueBetsFeaturePage() {
  return (
    <SeoPageLayout
      badge="VALUE BETTING / VALUE BETS / EDGE"
      title="Value Bet Scanner для поиска ставок с перевесом"
      description="Эта страница объясняет, как работает поиск value bets, как рассчитывается перевес в коэффициенте букмекера, зачем нужны fair odds и implied probability, и почему value betting — это не угадывание счетов, а математический подход к принятию решений."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое value bets</h2>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light mb-4">
          Value bets — это ставки, в которых вероятность исхода по модели выше, чем вероятность, заложенная в коэффициенте букмекера.
          Именно такие ситуации называют <strong className="text-white">ставками с перевесом</strong>. Если букмекерская линия оценивает исход в 50%, а модель считает,
          что реальная вероятность составляет 56%, возникает математический edge.
        </p>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light">
          QuantBet позиционируется не как сайт с «прогнозами на спорт», а как <strong className="text-white">value betting platform</strong>,
          <strong className="text-white"> betting analytics terminal</strong> и инструмент для оценки неэффективностей линии.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Target className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Поиск value bets</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Сервис ищет overpriced odds, сравнивая вероятности модели и implied probability букмекера.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <BrainCircuit className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">AI-фильтрация риска</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Даже если edge найден, AI risk manager может понизить сайз или заблокировать вход.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Оценка дистанции</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Value betting оценивается не одним матчем, а качеством решений на длинной дистанции.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Как QuantBet ищет перевес в коэффициенте</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            1. Система получает букмекерские коэффициенты и переводит их в <strong className="text-white">implied probability</strong>.
          </p>
          <p>
            2. ML-модель и вероятностный движок рассчитывают собственную оценку исхода, формируя <strong className="text-white">fair odds</strong>.
          </p>
          <p>
            3. Далее считается <strong className="text-white">betting edge</strong> — разница между рыночной ценой и модельной вероятностью.
          </p>
          <p>
            4. Поверх этого включается AI-слой: анализ состава, новостей, uncertainty, injuries risk, confidence и общего контекста матча.
          </p>
          <p>
            5. На выходе пользователь получает не просто «прогноз», а готовую decision-support аналитику для поиска value bets.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Почему value betting лучше, чем обычные прогнозы на футбол</h2>
        <div className="grid md:grid-cols-2 gap-4 md:gap-6">
          {[
            'Value betting опирается на вероятность и цену, а не на интуицию.',
            'Ставки с перевесом можно проверять через CLV и closing line value.',
            'Важен не winrate сам по себе, а качество цены входа.',
            'Модель помогает находить market inefficiency, а не просто выбирать фаворита.',
            'Сервис показывает, где коэффициент букмекера может быть неэффективным.',
            'Это ближе к betting analytics и управлению решением, чем к медийным прогнозам.',
          ].map((item) => (
            <div key={item} className="flex items-start gap-3 bg-white/[0.02] rounded-xl p-4 border border-white/[0.05]">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0 mt-0.5" />
              <span className="text-slate-300 font-light leading-relaxed">{item}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: value betting и поиск value bets</h2>
        <div className="space-y-5">
          <div>
            <h3 className="text-xl font-black text-white mb-2">Что такое value betting простыми словами?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Это поиск ставок, где коэффициент букмекера выше, чем должен быть по реальной вероятности исхода.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Чем value bets отличаются от прогнозов?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Прогноз может быть «нравится П1». Value bet — это ситуация, где П1 имеет положительное математическое ожидание.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Можно ли искать value bets вручную?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Да, но это требует постоянного сравнения fair odds, implied probability, модели вероятностей и рыночной цены. Поэтому value betting software существенно экономит время.
            </p>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20 text-center">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Ищете value bets системно?</h2>
        <p className="text-slate-300 font-light leading-relaxed max-w-3xl mx-auto mb-8">
          QuantBet объединяет поиск value bets, AI match analysis, CLV tracking, edge calculation и betting analytics в одном сервисе.
        </p>
        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <Link href="/register" className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-8 py-4 rounded-2xl transition-all">
            Создать аккаунт
          </Link>
          <Link href="/pricing" className="glass hover:bg-white/[0.05] text-white font-bold px-8 py-4 rounded-2xl transition-all">
            Посмотреть тарифы
          </Link>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/features/clv-tracking" className="text-blue-400 hover:text-blue-300 transition-colors">
          CLV Tracking
        </Link>
        {', '}
        <Link href="/guides/what-is-value-betting" className="text-blue-400 hover:text-blue-300 transition-colors">
          что такое value betting
        </Link>
        {', '}
        <Link href="/guides/betting-edge" className="text-blue-400 hover:text-blue-300 transition-colors">
          как считать betting edge
        </Link>
        {', '}
        <Link href="/guides/implied-probability" className="text-blue-400 hover:text-blue-300 transition-colors">
          implied probability
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}