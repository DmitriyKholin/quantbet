import type { Metadata } from 'next';
import Link from 'next/link';
import { BrainCircuit, ShieldAlert, Gauge, CheckCircle2 } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'AI Match Analysis — AI-анализ футбола и риска ставки',
  description:
    'AI Match Analysis от QuantBet помогает анализировать футбольные матчи, учитывать injuries risk, uncertainty, confidence, новости и контекст состава перед принятием решения по ставке.',
  alternates: {
    canonical: '/features/ai-match-analysis',
  },
  openGraph: {
    title: 'AI Match Analysis — AI-анализ футбола и риска ставки',
    description:
      'AI-анализ матчей, uncertainty, confidence, injuries risk и контекст перед ставкой.',
    url: '/features/ai-match-analysis',
  },
};

export default function AiMatchAnalysisFeaturePage() {
  return (
    <SeoPageLayout
      badge="AI MATCH ANALYSIS / AI BETTING ANALYTICS"
      title="AI-анализ матчей и контекста ставки"
      description="QuantBet использует AI не как маркетинговую надстройку, а как рабочий слой оценки риска. Сервис анализирует новости, составы, травмы, уровень неопределенности и confidence, чтобы не просто искать edge, а фильтровать плохие входы."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое AI match analysis</h2>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light mb-4">
          <strong className="text-white">AI match analysis</strong> — это анализ матча с учетом не только статистики и коэффициентов, но и контекстных факторов:
          составов, травм, мотивации, свежих новостей, нестабильности, late lineup changes и общего уровня хаоса.
        </p>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light">
          В QuantBet AI слой помогает не просто находить value betting opportunity, а понимать, насколько эта возможность пригодна для реального входа.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <BrainCircuit className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Confidence</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Показывает, насколько AI уверен в своей контекстной интерпретации матча.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Gauge className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Uncertainty</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Измеряет уровень хаоса и нестабильности матча перед стартом.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <ShieldAlert className="text-orange-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Injuries Risk</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Оценивает, насколько травмы и кадровые потери могут сломать модельный прогноз.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Зачем AI нужен в betting analytics</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            На бумаге матч может выглядеть как value bet, но в реальности перед игрой могут появиться новости, влияющие на reliability сигнала.
          </p>
          <p>
            AI match analysis помогает учитывать именно такие контекстные факторы и снижать риск blind entry.
          </p>
          <p>
            Это особенно важно для <strong className="text-white">football betting analytics</strong>, где один late scratch, ротация или нестандартная мотивация могут резко изменить качество ставки.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Что анализирует AI в QuantBet</h2>
        <div className="grid md:grid-cols-2 gap-4 md:gap-6">
          {[
            'Травмы и дисквалификации ключевых игроков.',
            'Подтверждение или неопределенность стартовых составов.',
            'Новостной фон и контекст команды.',
            'Признаки нестабильности и повышенной волатильности матча.',
            'Сочетание uncertainty, confidence и injuries risk.',
            'Причины, по которым сигнал может быть ALLOW, REDUCE или BLOCK.',
          ].map((item) => (
            <div key={item} className="flex items-start gap-3 bg-white/[0.02] rounded-xl p-4 border border-white/[0.05]">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0 mt-0.5" />
              <span className="text-slate-300 font-light leading-relaxed">{item}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: AI betting analysis</h2>
        <div className="space-y-5">
          <div>
            <h3 className="text-xl font-black text-white mb-2">AI заменяет модель вероятностей?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Нет. AI работает как слой контекста и risk management поверх вероятностной и ML-модели.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Зачем смотреть confidence и uncertainty вместе?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Потому что высокий uncertainty и низкий confidence — это плохой профиль для входа, даже если edge формально есть.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Можно ли использовать AI analysis для футбольных матчей каждый день?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Да, именно для этого он и нужен: для ежедневной фильтрации сигналов, а не только для редких ручных разборов.
            </p>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20 text-center">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Хотите использовать AI match analysis в работе?</h2>
        <p className="text-slate-300 font-light leading-relaxed max-w-3xl mx-auto mb-8">
          QuantBet сочетает AI-анализ матчей, value bet scanner, CLV tracking и backtesting в одном терминале для ставок и betting analytics.
        </p>
        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <Link href="/register" className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-8 py-4 rounded-2xl transition-all">
            Начать использовать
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
        <Link href="/guides/ai-match-analysis" className="text-blue-400 hover:text-blue-300 transition-colors">
          гайд по AI-анализу матча
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}