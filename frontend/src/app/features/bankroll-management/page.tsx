import type { Metadata } from 'next';
import Link from 'next/link';
import { ShieldCheck, TrendingUp, CheckCircle2, Target } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export const metadata: Metadata = {
  title: 'Bankroll Management — управление банкроллом в ставках',
  description:
    'Bankroll Management в QuantBet помогает контролировать риск, использовать дробный Келли, ограничивать exposure и строить более устойчивую стратегию value betting на дистанции.',
  alternates: {
    canonical: '/features/bankroll-management',
  },
  openGraph: {
    title: 'Bankroll Management — управление банкроллом в ставках',
    description:
      'Управление банкроллом, дробный Kelly criterion, риск, exposure и стабильность betting strategy.',
    url: '/features/bankroll-management',
  },
};

export default function BankrollManagementFeaturePage() {
  return (
    <SeoPageLayout
      badge="BANKROLL MANAGEMENT / KELLY / RISK"
      title="Bankroll Management для ставок на дистанции"
      description="Управление банкроллом — один из самых недооцененных элементов betting strategy. Даже сильная модель и положительный edge не спасут, если неправильно управлять размером ставки, риском и просадкой."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое bankroll management</h2>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light mb-4">
          <strong className="text-white">Bankroll management</strong> — это правила управления капиталом в ставках.
          Он определяет, какой процент банка допустимо ставить, как переживать просадки и как не разрушить стратегию из-за неверного сайзинга.
        </p>
        <p className="text-slate-300 leading-relaxed text-base md:text-lg font-light">
          В QuantBet bankroll management связан с оценкой edge, uncertainty, AI risk manager и backtesting.
        </p>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <ShieldCheck className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Контроль риска</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Помогает не завышать размер ставки даже при хорошем edge.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Дробный Келли</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Fractional Kelly помогает балансировать рост капитала и допустимую волатильность.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Target className="text-cyan-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Стабильность стратегии</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Правильный bankroll management делает value betting стратегию реалистичной на дистанции.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Почему bankroll management критичен</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Даже сильная стратегия с положительным expected value может показать неприятные losing streaks.
          </p>
          <p>
            Без контроля сайза и exposure пользователь начинает переоценивать edge, увеличивать ставки и ломать математику стратегии.
          </p>
          <p>
            Именно поэтому bankroll management в ставках — это не опция, а базовая часть профессионального betting analytics подхода.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">Что помогает делать QuantBet</h2>
        <div className="grid md:grid-cols-2 gap-4 md:gap-6">
          {[
            'Оценивать размер ставки относительно банка.',
            'Использовать fractional Kelly в backtesting.',
            'Снижать сайз при повышенном uncertainty.',
            'Не переоценивать сигналы с высокой волатильностью.',
            'Смотреть drawdown и устойчивость стратегии.',
            'Подходить к value betting как к системному процессу, а не к импульсивной игре.',
          ].map((item) => (
            <div key={item} className="flex items-start gap-3 bg-white/[0.02] rounded-xl p-4 border border-white/[0.05]">
              <CheckCircle2 size={18} className="text-emerald-400 shrink-0 mt-0.5" />
              <span className="text-slate-300 font-light leading-relaxed">{item}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ: управление банкроллом в ставках</h2>
        <div className="space-y-5">
          <div>
            <h3 className="text-xl font-black text-white mb-2">Что важнее: edge или bankroll management?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Они одинаково важны. Edge создает матожидание, а bankroll management позволяет это ожидание дожить до длинной дистанции.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Зачем нужен дробный Kelly criterion?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Полный Келли может быть слишком агрессивным, а дробный Келли делает стратегию более устойчивой и практичной.
            </p>
          </div>
          <div>
            <h3 className="text-xl font-black text-white mb-2">Можно ли выигрывать без bankroll management?</h3>
            <p className="text-slate-400 font-light leading-relaxed">
              Короткое время — возможно. На длинной дистанции отсутствие дисциплины по сайзу обычно разрушает даже сильную стратегию.
            </p>
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20 text-center">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Хотите строить стратегию с контролем риска?</h2>
        <p className="text-slate-300 font-light leading-relaxed max-w-3xl mx-auto mb-8">
          QuantBet объединяет bankroll management, backtesting, value bets, CLV tracking и AI risk analysis в одном терминале.
        </p>
        <div className="flex flex-col sm:flex-row justify-center gap-4">
          <Link href="/register" className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-8 py-4 rounded-2xl transition-all">
            Начать
          </Link>
          <Link href="/pricing" className="glass hover:bg-white/[0.05] text-white font-bold px-8 py-4 rounded-2xl transition-all">
            Тарифы
          </Link>
        </div>
      </section>

      <section className="text-sm md:text-base text-slate-500 font-light leading-relaxed">
        Связанные страницы:{' '}
        <Link href="/features/backtesting" className="text-blue-400 hover:text-blue-300 transition-colors">
          Backtesting
        </Link>
        {', '}
        <Link href="/guides/betting-edge" className="text-blue-400 hover:text-blue-300 transition-colors">
          betting edge
        </Link>
        .
      </section>
    </SeoPageLayout>
  );
}