"use client";

import { useEffect, useRef, useState } from "react";
import { LEAGUE_ECE, PROOF } from "@/lib/proof-stats";

const MAX_SCALE = 8; // % — верх шкалы

export function LeagueEceChart() {
  const ref = useRef<HTMLDivElement>(null);
  const [go, setGo] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(
      ([e]) => { if (e.isIntersecting) { setGo(true); io.disconnect(); } },
      { threshold: 0.2 }
    );
    io.observe(el);
    return () => io.disconnect();
  }, []);

  return (
    <div ref={ref} className="w-full">
      <div className="flex items-baseline justify-between mb-4 flex-wrap gap-2">
        <div className="text-[10px] font-mono uppercase tracking-widest text-emerald-400">
          Калибровка по лигам · ECE
        </div>
        <div className="text-[10px] font-mono text-slate-600">
          средний {PROOF.eceAvgPct}% · чем ниже, тем точнее
        </div>
      </div>

      <div className="space-y-1.5">
        {LEAGUE_ECE.map((l, i) => {
          const w = Math.min(100, (l.ecePct / MAX_SCALE) * 100);
          const good = l.ecePct < 5;
          return (
            <div key={l.name} className="grid grid-cols-[110px_1fr_82px] items-center gap-2">
              <span className="text-[10px] font-mono text-slate-400 truncate" title={l.name}>
                {l.name}
              </span>
              <div className="relative h-3 bg-white/[0.04] rounded-sm overflow-hidden">
                {/* Порог 5% */}
                <div
                  className="absolute inset-y-0 w-px bg-white/15 z-10"
                  style={{ left: `${(5 / MAX_SCALE) * 100}%` }}
                />
                <div
                  className={`absolute inset-y-0 left-0 rounded-sm transition-all ease-out ${
                    good
                      ? "bg-gradient-to-r from-emerald-500/70 to-emerald-400/40"
                      : "bg-gradient-to-r from-yellow-500/60 to-orange-400/40"
                  }`}
                  style={{
                    width: go ? `${w}%` : "0%",
                    transitionDuration: "900ms",
                    transitionDelay: `${i * 55}ms`,
                  }}
                />
              </div>
              <span className="text-[10px] font-mono text-right">
                <span className={good ? "text-emerald-400" : "text-yellow-400"}>
                  {l.ecePct.toFixed(2)}%
                </span>
                <span className="text-slate-700 ml-1">{l.matches}</span>
              </span>
            </div>
          );
        })}
      </div>

      <div className="flex items-center gap-4 mt-4 pt-3 border-t border-white/[0.05] text-[10px] font-mono text-slate-600 flex-wrap">
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-2 rounded-sm bg-emerald-500/60" /> &lt; 5% хорошо
        </span>
        <span className="flex items-center gap-1.5">
          <span className="w-3 h-2 rounded-sm bg-yellow-500/60" /> &gt; 5% слабее
        </span>
        <span className="ml-auto">справа — число матчей</span>
      </div>

      <p className="text-[11px] text-slate-500 mt-3 leading-relaxed">
        Показываем и слабые лиги. Primeira Liga и Лига Чемпионов калиброваны хуже
        среднего — на малой выборке модель менее уверена, и мы это не прячем.
      </p>
    </div>
  );
}
