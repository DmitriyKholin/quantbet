'use client';

import { useMemo, useState } from 'react';
import Link from 'next/link';
import { Calculator, ShieldAlert, Sigma, TrendingUp } from 'lucide-react';
import { SeoPageLayout } from '@/components/seo/seo-page-layout';

export default function KellyCalculatorPage() {
  const [odds, setOdds] = useState('2.20');
  const [probability, setProbability] = useState('50');
  const [bankroll, setBankroll] = useState('100000');
  const [fraction, setFraction] = useState('25');

  const result = useMemo(() => {
    const o = Number(odds.replace(',', '.'));
    const pPct = Number(probability.replace(',', '.'));
    const bank = Number(bankroll.replace(',', '.'));
    const fPct = Number(fraction.replace(',', '.'));

    if (!Number.isFinite(o) || o <= 1 || !Number.isFinite(pPct) || pPct <= 0 || pPct >= 100 || !Number.isFinite(bank) || bank <= 0) {
      return null;
    }

    const p = pPct / 100;
    const b = o - 1;
    const q = 1 - p;
    const fullKelly = (b * p - q) / b;
    const safeFullKelly = Math.max(0, fullKelly);
    const fractionalKelly = safeFullKelly * Math.max(0, Math.min(100, fPct)) / 100;

    return {
      fullKellyPct: safeFullKelly * 100,
      fractionalKellyPct: fractionalKelly * 100,
      stake: bank * fractionalKelly,
      evPct: (p * o - 1) * 100,
      hasValue: p * o - 1 > 0,
    };
  }, [odds, probability, bankroll, fraction]);

  return (
    <SeoPageLayout
      badge="TOOLS / KELLY CRITERION"
      title="Kelly Calculator"
      description="Калькулятор критерия Келли: оцените размер ставки от банка на основе коэффициента, вероятности модели и выбранной доли Kelly."
    >
      <section className="glass rounded-[2rem] p-6 md:p-10 border border-emerald-500/20">
        <div className="flex items-center gap-3 mb-6">
          <div className="bg-emerald-500/10 border border-emerald-500/20 rounded-2xl p-3">
            <Calculator size={22} className="text-emerald-400" />
          </div>
          <h2 className="text-2xl md:text-3xl font-black text-white">Kelly stake calculator</h2>
        </div>

        <div className="grid lg:grid-cols-2 gap-6 md:gap-8">
          <div className="space-y-5">
            {[
              ['Коэффициент', odds, setOdds, '2.20'],
              ['Вероятность модели (%)', probability, setProbability, '50'],
              ['Банкролл', bankroll, setBankroll, '100000'],
              ['Доля Kelly (%)', fraction, setFraction, '25'],
            ].map(([label, value, setter, placeholder]) => (
              <div key={String(label)}>
                <label className="block text-[10px] md:text-xs font-bold text-slate-500 mb-2 uppercase tracking-widest">
                  {String(label)}
                </label>
                <input
                  type="text"
                  value={String(value)}
                  onChange={(e) => (setter as React.Dispatch<React.SetStateAction<string>>)(e.target.value)}
                  placeholder={String(placeholder)}
                  className="w-full bg-[#0a0f1a] border border-white/[0.05] rounded-2xl px-4 py-3 text-white focus:outline-none focus:border-emerald-500/50 transition-all"
                />
              </div>
            ))}
          </div>

          <div className="bg-[#0a0f1a] border border-white/[0.05] rounded-[1.5rem] p-6 md:p-8 flex flex-col justify-center">
            <div className="text-[10px] uppercase tracking-widest font-bold text-slate-500 mb-3 flex items-center gap-2">
              <Sigma size={14} className="text-emerald-400" />
              Результат
            </div>

            {result ? (
              <>
                <div className={result.hasValue ? 'text-4xl md:text-5xl font-black tracking-tighter mb-3 text-emerald-400' : 'text-4xl md:text-5xl font-black tracking-tighter mb-3 text-red-400'}>
                  {result.stake.toFixed(0)}
                </div>
                <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base mb-4">
                  Рекомендуемый размер ставки по выбранной доле Kelly.
                </div>
                <div className="grid grid-cols-2 gap-3 text-sm">
                  <div className="rounded-2xl border border-white/[0.05] bg-white/[0.02] p-4">
                    <div className="text-slate-500 uppercase tracking-widest text-[10px] font-bold mb-1">Full Kelly</div>
                    <div className="text-white font-black">{result.fullKellyPct.toFixed(2)}%</div>
                  </div>
                  <div className="rounded-2xl border border-white/[0.05] bg-white/[0.02] p-4">
                    <div className="text-slate-500 uppercase tracking-widest text-[10px] font-bold mb-1">Fractional</div>
                    <div className="text-white font-black">{result.fractionalKellyPct.toFixed(2)}%</div>
                  </div>
                  <div className="rounded-2xl border border-white/[0.05] bg-white/[0.02] p-4 col-span-2">
                    <div className="text-slate-500 uppercase tracking-widest text-[10px] font-bold mb-1">Expected Value</div>
                    <div className={result.hasValue ? 'text-emerald-400 font-black' : 'text-red-400 font-black'}>
                      {result.evPct > 0 ? '+' : ''}{result.evPct.toFixed(2)}%
                    </div>
                  </div>
                </div>
              </>
            ) : (
              <div className="text-slate-400 font-light leading-relaxed text-sm md:text-base">
                Введите корректные odds, probability, bankroll и Kelly fraction.
              </div>
            )}
          </div>
        </div>
      </section>

      <section className="grid md:grid-cols-3 gap-4 md:gap-6">
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <TrendingUp className="text-emerald-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Kelly оптимизирует рост</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Формула оценивает долю банка, которую математически рационально поставить при положительном edge.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <ShieldAlert className="text-orange-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Fractional Kelly</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            На практике часто используют 10–25% Kelly, чтобы снизить волатильность и риск ошибки модели.
          </p>
        </div>
        <div className="glass rounded-[1.5rem] p-6 border border-white/[0.05]">
          <Sigma className="text-blue-400 mb-4" size={24} />
          <h3 className="text-xl font-black text-white mb-2">Без value ставка = 0</h3>
          <p className="text-slate-400 font-light leading-relaxed">
            Если expected value отрицательный, Kelly не рекомендует ставку.
          </p>
        </div>
      </section>

      <section className="glass rounded-[2rem] p-6 md:p-10 border border-blue-500/20">
        <h2 className="text-2xl md:text-3xl font-black text-white mb-4">Полезно также</h2>
        <div className="flex flex-wrap gap-3">
          <Link href="/tools/value-bet-calculator" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Value Bet Calculator
          </Link>
          <Link href="/glossary/implied-probability" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Implied Probability
          </Link>
          <Link href="/betting/fair-odds" className="px-4 py-2 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 font-bold text-sm">
            Fair Odds
          </Link>
        </div>
      </section>
    </SeoPageLayout>
  );
}
