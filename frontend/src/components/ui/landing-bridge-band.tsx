import { BrainCircuit, Target, TrendingUp } from 'lucide-react';
export function LandingBridgeBand() {
  return (
    // Уменьшены отступы (py-4 md:py-5 вместо py-6 md:py-8) и добавлен border-t для четкой границы
    <section className="relative z-20 bg-[#030712] py-4 md:py-5 overflow-hidden border-t border-white/[0.05]">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(59,130,246,0.08)_0%,transparent_65%)] pointer-events-none"></div>
      <div className="max-w-7xl mx-auto px-6 relative z-10">
        <div className="glass rounded-[1.25rem] md:rounded-[1.75rem] border-white/[0.05] px-5 py-4 md:px-8 md:py-5 flex flex-col md:flex-row md:items-center md:justify-between gap-4 md:gap-8">
          <div className="flex items-center gap-3 min-w-0">
            <span className="w-2 h-2 rounded-full bg-cyan-400 shadow-[0_0_10px_rgba(34,211,238,0.8)] animate-pulse shrink-0"></span>
            <p className="text-[10px] md:text-xs font-mono uppercase tracking-[0.22em] text-slate-400">
              Рынок / AI / CLV — единый контур принятия решений
            </p>
          </div>
          <div className="grid grid-cols-3 gap-3 md:gap-4">
            <div className="bg-white/[0.03] border border-white/[0.05] rounded-xl px-3 py-3 md:px-4 md:py-3 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <TrendingUp size={14} className="text-blue-400 shrink-0" />
                <span className="text-[9px] md:text-[10px] font-bold uppercase tracking-widest text-slate-500">
                  Market
                </span>
              </div>
              <div className="text-sm md:text-base font-black text-white tracking-tight">Live line</div>
            </div>
            <div className="bg-white/[0.03] border border-white/[0.05] rounded-xl px-3 py-3 md:px-4 md:py-3 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <BrainCircuit size={14} className="text-cyan-400 shrink-0" />
                <span className="text-[9px] md:text-[10px] font-bold uppercase tracking-widest text-slate-500">
                  AI
                </span>
              </div>
              <div className="text-sm md:text-base font-black text-white tracking-tight">Chaos filter</div>
            </div>
            <div className="bg-white/[0.03] border border-white/[0.05] rounded-xl px-3 py-3 md:px-4 md:py-3 min-w-0">
              <div className="flex items-center gap-2 mb-1">
                <Target size={14} className="text-emerald-400 shrink-0" />
                <span className="text-[9px] md:text-[10px] font-bold uppercase tracking-widest text-slate-500">
                  CLV
                </span>
              </div>
              <div className="text-sm md:text-base font-black text-white tracking-tight">Edge audit</div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}