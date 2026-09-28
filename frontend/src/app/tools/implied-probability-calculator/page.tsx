'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Calculator, Percent, Sigma } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';
import { BreadcrumbsJsonLd, FAQJsonLd } from '@/components/seo/structured-data';

type OddsFormat = 'decimal' | 'fractional' | 'american';

function parseFractional(input: string): number | null {
  const normalized = input.trim().replace(/\s+/g, '');
  const parts = normalized.split('/');
  if (parts.length !== 2) return null;
  const numerator = Number(parts[0]);
  const denominator = Number(parts[1]);
  if (!Number.isFinite(numerator) || !Number.isFinite(denominator) || denominator <= 0) return null;
  return numerator / denominator + 1;
}

function parseAmerican(input: string): number | null {
  const value = Number(input);
  if (!Number.isFinite(value) || value === 0) return null;
  if (value > 0) {
    return value / 100 + 1;
  }
  return 100 / Math.abs(value) + 1;
}

export default function ImpliedProbabilityCalculatorPage() {
  const [format, setFormat] = useState<OddsFormat>('decimal');
  const [oddsInput, setOddsInput] = useState('2.40');

  const decimalOdds = useMemo(() => {
    if (format === 'decimal') {
      const value = Number(oddsInput.replace(',', '.'));
      return Number.isFinite(value) && value > 1 ? value : null;
    }
    if (format === 'fractional') {
      return parseFractional(oddsInput);
    }
    return parseAmerican(oddsInput);
  }, [format, oddsInput]);

  const impliedProbability = useMemo(() => {
    if (!decimalOdds || decimalOdds <= 1) return null;
    return (1 / decimalOdds) * 100;
  }, [decimalOdds]);

  const faqItems = [
    {
      question: 'Как считается implied probability?',
      answer: 'Implied probability рассчитывается по формуле 1 / odds. Например, коэффициент 2.00 соответствует вероятности 50%.',
    },
    {
      question: 'Зачем считать implied probability?',
      answer: 'Чтобы понимать, какую вероятность подразумевает коэффициент букмекера, и сравнивать её с собственной модельной оценкой.',
    },
    {
      question: 'Чем implied probability полезна в value betting?',
      answer: 'Value bet появляется тогда, когда вероятность по вашей модели выше, чем implied probability букмекера.',
    },
  ];

  return (
    <SeoPageLayout
      badge="TOOLS / IMPLIED PROBABILITY / CALCULATOR"
      title="Implied Probability Calculator"
      description="Рассчитайте implied probability по коэффициенту букмекера, поймите логику цены рынка и используйте это для более осознанного анализа ставок."
    >
      <BreadcrumbsJsonLd
        items={[
          { name: 'Главная', url: 'https://quantbet.ru/' },
          { name: 'Betting Tools', url: 'https://quantbet.ru/tools' },
          { name: 'Implied Probability Calculator', url: 'https://quantbet.ru/tools/implied-probability-calculator' },
        ]}
      />
      <FAQJsonLd items={faqItems} />

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-blue-500/10 border border-blue-500/20 rounded-2xl p-3">
            <Calculator size={22} className="text-blue-400" />
          </div>
          <h2 className="text-2xl md:text-3xl font-black text-white">Калькулятор вероятности по коэффициенту</h2>
        </div>

        <div className="grid lg:grid-cols-2 gap-6 md:gap-8">
          <div className="space-y-5">
            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Формат коэффициента
              </label>
              <select
                value={format}
                onChange={(e) => setFormat(e.target.value as OddsFormat)}
                className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-2xl px-4 py-3 text-white focus:outline-none focus:border-blue-500/50 transition-all"
              >
                <option value="decimal">Decimal odds</option>
                <option value="fractional">Fractional odds</option>
                <option value="american">American odds</option>
              </select>
            </div>

            <div>
              <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                Значение коэффициента
              </label>
              <input
                type="text"
                value={oddsInput}
                onChange={(e) => setOddsInput(e.target.value)}
                placeholder={format === 'decimal' ? '2.40' : format === 'fractional' ? '7/5' : '+140'}
                className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-2xl px-4 py-3 text-white focus:outline-none focus:border-blue-500/50 transition-all"
              />
            </div>
          </div>

          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-[1.5rem] p-6 md:p-8 flex flex-col justify-center">
            <div className="text-[10px] uppercase tracking-widest font-bold text-slate-500 mb-3 flex items-center gap-2">
              <Percent size={14} className="text-blue-400" />
              Результат
            </div>

            {impliedProbability !== null ? (
              <>
                <div className="text-4xl md:text-5xl font-black text-white tracking-tighter mb-3">
                  {impliedProbability.toFixed(2)}%
                </div>
                <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base">
                  Это implied probability — вероятность, которую рынок закладывает в текущий коэффициент.
                </div>
                <div className="mt-5 rounded-2xl border border-blue-500/20 bg-blue-500/10 p-4 text-sm text-slate-200">
                  Формула: <span className="font-black text-white">1 / decimal odds × 100</span>
                </div>
              </>
            ) : (
              <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base">
                Введите корректный коэффициент, чтобы увидеть implied probability.
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-white/[0.05]">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Что такое implied probability</h2>
        <div className="space-y-4 text-slate-300 font-light leading-relaxed text-base md:text-lg">
          <p>
            Implied probability — это вероятность, которую букмекер или рынок закладывает в коэффициент.
          </p>
          <p>
            Например, odds 2.00 означают 50%, odds 2.40 означают 41.67%, а odds 1.50 соответствуют 66.67%.
          </p>
          <p>
            Эта метрика нужна, чтобы сравнивать букмекерскую цену с модельной вероятностью и находить betting edge.
          </p>
        </div>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <h3 className="text-xl font-black text-white mb-2">Пример 1</h3>
          <p className="text-slate-400 font-light leading-relaxed">Decimal odds 2.40 → implied probability 41.67%</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <h3 className="text-xl font-black text-white mb-2">Пример 2</h3>
          <p className="text-slate-400 font-light leading-relaxed">Fractional odds 7/5 → decimal 2.40 → 41.67%</p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <h3 className="text-xl font-black text-white mb-2">Пример 3</h3>
          <p className="text-slate-400 font-light leading-relaxed">American odds +140 → decimal 2.40 → 41.67%</p>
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
        <div className="flex items-center gap-2 mb-4">
          <Sigma size={16} className="text-blue-400" />
          <h2 className="text-2xl md:text-3xl font-black text-white">Полезно также</h2>
        </div>
        <div className="flex flex-wrap gap-3">
          <Link href="/tools/value-bet-calculator" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Value Bet Calculator
          </Link>
          <Link href="/betting/implied-probability-calculator" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Что такое Implied Probability
          </Link>
          <Link href="/betting/fair-odds" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Fair Odds
          </Link>
          <Link href="/betting/value-betting" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Value Betting
          </Link>
          <Link href="/betting" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Betting Guides
          </Link>
        </div>
      </section>
    </SeoPageLayout>
  );
}
