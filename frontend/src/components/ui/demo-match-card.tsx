"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { ArrowRight, Zap, BarChart2 } from "lucide-react";
import { DEMO_MATCH as M, DEMO_EDGE, PROOF } from "@/lib/proof-stats";

function ProbBar({
  label, model, market, accent, go, delay,
}: {
  label: string; model: number; market: number;
  accent: "cyan" | "emerald" | "slate"; go: boolean; delay: number;
}) {
  const grad = {
    cyan: "from-cyan-500/80 to-cyan-400/30",
    emerald: "from-emerald-500/80 to-emerald-400/30",
    slate: "from-slate-500/60 to-slate-500/20",
  }[accent];
  const txt = {
    cyan: "text-cyan-400", emerald: "text-emerald-400", slate: "text-slate-400",
  }[accent];

  return (
    <div className="space-y-1.5">
      <div className="flex justify-between text-xs font-mono">
        <span className="font-bold text-slate-200">{label}</span>
        <span>
          <span className={`font-black text-sm ${txt}`}>{model}%</span>
          <span className="text-slate-600 ml-2">рынок {market}%</span>
        </span>
      </div>
      <div className="relative h-2 bg-white/[0.05] rounded-full overflow-hidden">
        <div className="absolute inset-y-0 left-0 bg-white/[0.10] rounded-full"
             style={{ width: `${market}%` }} />
        <div
          className={`absolute inset-y-0 left-0 rounded-full bg-gradient-to-r ${grad} transition-all ease-out`}
          style={{
            width: go ? `${model}%` : "0%",
            transitionDuration: "1100ms",
            transitionDelay: `${delay}ms`,
          }}
        />
      </div>
    </div>
  );
}

export function DemoMatchCard() {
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
    <div ref={ref}
         className="w-full max-w-3xl mx-auto rounded-2xl border border-white/[0.08] bg-[#070d18]/80 backdrop-blur-xl overflow-hidden">
      <div className="flex items-center justify-between px-5 py-3 border-b border-white/[0.05] bg-white/[0.02] gap-2 flex-wrap">
        <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-widest text-slate-500">
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" />
          {M.league} · {M.date}
        </div>
        <div className="text-[10px] font-mono text-cyan-500/70 uppercase tracking-widest">
          Демо · без регистрации
        </div>
      </div>

      <div className="px-5 pt-5 pb-4">
        <div className="flex items-start justify-between gap-4 flex-wrap">
          <div>
            <h3 className="text-xl font-black text-white tracking-tight">
              {M.home} <span className="text-slate-600 font-light">vs</span> {M.away}
            </h3>
            <p className="text-xs text-slate-500 mt-1 font-mono">
              Poisson xG {M.homeXg} – {M.awayXg} · ТБ2.5 {M.over25}% · ОЗ {M.bttsYes}%
            </p>
          </div>
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-cyan-500/10 border border-cyan-500/20 text-xs font-bold text-cyan-400">
            <Zap size={12} />
            {DEMO_EDGE.outcome} +{DEMO_EDGE.deltaPp} п.п. к рынку
          </div>
        </div>
      </div>

      <div className="px-5 pb-5 space-y-3">
        <ProbBar label="П1" model={M.prob1} market={M.implied1} accent="slate"   go={go} delay={0} />
        <ProbBar label="X"  model={M.probX} market={M.impliedX} accent="slate"   go={go} delay={120} />
        <ProbBar label="П2" model={M.prob2} market={M.implied2} accent="emerald" go={go} delay={240} />
        <p className="text-[10px] text-slate-600 font-mono pt-1 leading-relaxed">
          Тонкая полоса — вероятность {M.bookmaker} после снятия маржи.
          Яркая — наша модель.
        </p>
      </div>

      <div className="mx-5 mb-5 p-4 rounded-xl bg-white/[0.02] border border-white/[0.04]">
        <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-widest text-blue-400 mb-2">
          <BarChart2 size={12} /> Как получена цифра
        </div>
        <p className="text-sm text-slate-300 leading-relaxed font-light">
          CatBoost на {PROOF.nFeatures} признаках (xG-разность, Elo, форма, отдых)
          + Poisson по распределению счёта. Бленд для этой лиги:{' '}
          <span className="font-mono text-slate-200">
            ML {Math.round(M.blend.ml * 100)}% / Poisson {Math.round(M.blend.poisson * 100)}%
          </span>. Модель даёт Японии {M.prob2}% против {M.implied2}% у рынка —
          расхождение {DEMO_EDGE.deltaPp} п.п.
        </p>
        <div className="flex gap-3 mt-3 text-[10px] font-mono text-slate-500 flex-wrap">
          <span>Коэф. {M.odds.home} / {M.odds.draw} / {M.odds.away}</span>
          <span>·</span>
          <span>Источник {M.bookmaker}</span>
        </div>
      </div>

      <div className="px-5 pb-5">
        <Link href="/register"
              className="group flex items-center justify-between w-full px-5 py-4 rounded-xl bg-blue-600 hover:bg-blue-500 transition-colors gap-3">
          <div className="min-w-0">
            <div className="text-white font-black text-sm">Остальные матчи внутри</div>
            <div className="text-blue-200/70 text-xs font-mono truncate">
              {PROOF.nLeagues} лиг · расхождения с рынком · движение линии
            </div>
          </div>
          <ArrowRight size={18} className="text-white group-hover:translate-x-1 transition-transform shrink-0" />
        </Link>
      </div>
    </div>
  );
}
