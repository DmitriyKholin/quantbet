'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Calculator, Sigma, TrendingUp, ShieldAlert } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

export default function ValueBetCalculatorPage() {
  const [odds, setOdds] = useState('2.40');
  const [probability, setProbability] = useState('48');

  const parsedOdds = useMemo(() => {
    const value = Number(odds.replace(',', '.'));
    return Number.isFinite(value) && value > 1 ? value : null;
  }, [odds]);

  const parsedProbability = useMemo(() => {
    const value = Number(probability.replace(',', '.'));
    return Number.isFinite(value) && value >= 0 && value <= 100 ? value : null;
  }, [probability]);

  const result = useMemo(() => {
    if (!parsedOdds || parsedProbability === null) return null;
    const modelProbability = parsedProbability / 100;
    const expectedValue = modelProbability * parsedOdds - 1;
    const impliedProbability = (1 / parsedOdds) * 100;
    return {
      expectedValuePct: expectedValue * 100,
      impliedProbability,
      hasValue: expectedValue > 0,
    };
  }, [parsedOdds, parsedProbability]);

  const faqItems = [
    {
      question: 'Что такое value bet?',
      answer:
        'Value bet — это ставка, где вероятность по вашей модели выше, чем вероятность, заложенная в коэффициенте букмекера.',
    },
    {
      question: 'Как считается expected value?',
      answer:
        'Упрощенно expected value считается по формуле: probability × odds - 1. Если результат положительный, ставка имеет value.',
    },
    {
      question: 'Гарантирует ли положительный EV выигрыш?',
      answer:
        'Нет. Положительный expected value говорит о математическом преимуществе на дистанции, но не гарантирует исход отдельного матча.',
    },
  ];

  return (
    <SeoPageLayout
      badge="TOOLS / VALUE BET / EXPECTED VALUE"
      title="Value Bet Calculator"
      description="Проверьте, есть ли математический перевес в ставке: введите коэффициент букмекера и свою оценку вероятности, чтобы рассчитать expected value."
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Betting Tools', url: 'https://quantbet.ru/tools' },
          { name: 'Value Bet Calculator', url: 'https://quantbet.ru/tools/value-bet-calculator' },
        ]}
      />
      <FAQJsonLd items={faqItems} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-2xl p-3">
            <Calculator size={22} className="text-emerald-400" />
          </div>
          <h2 className="text-2xl md:text-3xl font-black text-white">Калькулятор value bet</h2>
        </div>

        <div className="grid lg:grid-cols-2 gap-6 md:gap-8">
          <div className="space-y-5">
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Коэффициент букмекера
              </label>
              <input
                type="text"
                value={odds}
                onChange={(e) => setOdds(e.target.value)}
                placeholder="2.40"
                className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-2xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500/50 transition-all"
              />
            </div>

            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Ваша оценка вероятности (%)
              </label>
              <input
                type="text"
                value={probability}
                onChange={(e) => setProbability(e.target.value)}
                placeholder="48"
                className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-2xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500/50 transition-all"
              />
            </div>
          </div>

          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-[1.5rem] p-6 md:p-8 flex flex-col justify-center">
            <div className="text-[10px] uppercase tracking-widest font-bold text-slate-500 mb-3 flex items-center gap-2">
              <Sigma size={14} className="text-emerald-400" />
              Результат
            </div>

            {result ? (
              <>
                <div className={`text-4xl md:text-5xl font-black tracking-tighter mb-3 ${result.hasValue ? 'text-emerald-400' : 'text-red-400'}`}>
                  {result.expectedValuePct > 0 ? '+' : ''}
                  {result.expectedValuePct.toFixed(2)}%
                </div>

                <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base mb-4">
                  {result.hasValue
                    ? 'Ставка выглядит как value bet: expected value положительный.'
                    : 'Value не обнаружено: expected value отрицательный или нулевой.'}
                </div>

                <div className={`rounded-2xl border p-4 text-sm ${result.hasValue ? 'border-emerald-500/20 bg-emerald-500/10 text-emerald-300' : 'border-red-500/20 bg-red-500/10 text-red-300'}`}>
                  {result.hasValue ? 'Есть value' : 'Нет value'}
                </div>

                <div className="mt-4 rounded-2xl border border-white/[0.05] bg-white/[0.02] p-4 text-sm text-slate-300">
                  Implied probability рынка: <span className="font-black text-white">{result.impliedProbability.toFixed(2)}%</span>
                </div>
              </>
            ) : (
              <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base">
                Введите корректные odds и probability, чтобы рассчитать expected value.
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое value bet</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Value bet — это ставка, в которой ваша оценка вероятности выше, чем вероятность, заложенная в коэффициент букмекера.
          </p>
          <p>
            Например, если коэффициент 2.40 подразумевает 41.67%, а вы оцениваете исход в 48%, может возникать положительное expected value.
          </p>
          <p>
            Именно такие ситуации и ищут value betting стратегии.
          </p>
        </div>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Positive EV</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Если expected value выше нуля, ставка может иметь математический перевес.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Sigma className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Model vs Market</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Value появляется, когда вероятность модели выше, чем implied probability букмекера.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <ShieldAlert className="text-orange-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Risk matters</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Даже при value важно учитывать риск, uncertainty и bankroll management.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-6">FAQ</h2>
        <div className="space-y-5">
          {faqItems.map((item) => (
            <div key={item.question}>
              <h3 className="text-xl font-black text-white mb-2">{item.question}</h3>
              <p className="text-slate-400 font-light leading-relaxed">{item.answer}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Полезно также</h2>
        <div className="flex flex-wrap gap-3">
          <Link href="/tools/implied-probability-calculator" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Implied Probability Calculator
          </Link>
          <Link href="/betting/value-betting" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Что такое Value Betting
          </Link>
          <Link href="/betting/fair-odds" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Fair Odds
          </Link>
          <Link href="/betting/closing-line-value" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Closing Line Value
          </Link>
          <Link href="/betting" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Betting Guides
          </Link>
        </div>
      </section>
    </SeoPageLayout>
  );
}
