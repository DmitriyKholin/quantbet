'use client';

import Link from 'next/link';
import { ArrowRight, BrainCircuit, Target, Lock } from 'lucide-react';
import { ShimmerHighlight } from '@/components/ui/shimmer-highlight';

export function ArticleCta() {
  return (
    <div className="my-10 relative glass border-blue-500/30 p-6 md:p-8 rounded-3xl overflow-hidden group">
      <div className="absolute -right-10 -top-10 w-[200px] h-[200px] bg-blue-600/20 blur-[60px] rounded-full pointer-events-none mix-blend-screen transition-opacity group-hover:opacity-100 opacity-50"></div>
      
      <div className="relative z-10 flex flex-col md:flex-row items-start md:items-center justify-between gap-6">
        <div className="max-w-xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[10px] font-black uppercase tracking-widest mb-4 shadow-[0_0_10px_rgba(59,130,246,0.15)]">
            <Lock size={12} />
            Скрытые данные по матчу
          </div>
          <h3 className="text-xl md:text-2xl font-black text-white tracking-tight mb-2">
            Узнай точные вероятности и Fair Odds
          </h3>
          <p className="text-sm md:text-base text-slate-400 font-light leading-relaxed">
            Толпа ставит на эмоциях, профессионалы — на математике. Посмотри, как алгоритмы QuantBet оценивают этот матч: перевес над линией (Edge), скрытая маржа и AI-риск-факторы.
          </p>
        </div>

        <div className="w-full md:w-auto shrink-0 flex flex-col gap-3">
          <Link
            href="/register"
            className="group/btn relative flex items-center justify-center bg-blue-600 text-white font-black px-6 py-4 rounded-2xl text-sm transition-all duration-300 shadow-[0_0_20px_rgba(37,99,235,0.3)] hover:shadow-[0_0_30px_rgba(37,99,235,0.5)] hover:-translate-y-1"
          >
            <ShimmerHighlight shimmerColor="rgba(255,255,255,0.2)">
              <span className="flex items-center gap-2 relative z-10">
                Открыть терминал
                <ArrowRight size={18} className="group-hover/btn:translate-x-1 transition-transform" />
              </span>
            </ShimmerHighlight>
          </Link>
          <div className="flex items-center justify-center gap-4 text-[10px] uppercase font-bold tracking-widest text-slate-500">
            <span className="flex items-center gap-1"><Target size={12} className="text-emerald-400"/> CLV Tracking</span>
            <span className="flex items-center gap-1"><BrainCircuit size={12} className="text-cyan-400"/> AI Filter</span>
          </div>
        </div>
      </div>
    </div>
  );
}