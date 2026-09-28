"use client";

import { useState } from "react";
import Link from "next/link";
import { Lock, Zap, TrendingUp, BrainCircuit, ChevronRight } from "lucide-react";
import { PROOF } from "@/lib/proof-stats";

/** Все три матча — из backend/models/latest_predictions.json. */
const MATCHES = [
  {
    id: 3615, home: "Бразилия", away: "Япония", time: "17:00",
    p1: 43.7, px: 27.7, p2: 28.5,
    m1: 55.0, mx: 26.4, m2: 18.7,
    xg: "1.2 – 0.9", over25: 34.9,
    odds: "1.78 / 3.71 / 5.24",
    tag: "value", tagText: "П2 +9.8 п.п.",
    note: "Модель ниже рынка по фавориту и выше по гостям. Бленд ML 80 / Poisson 20.",
  },
  {
    id: 3618, home: "Германия", away: "Парагвай", time: "20:30",
    p1: 66.2, px: 20.8, p2: 13.0,
    m1: 70.9, mx: 19.0, m2: 10.3,
    xg: "2.86 – 0.77", over25: 68.2,
    odds: "1.38 / 5.15 / 9.50",
    tag: "watch", tagText: "П1 −4.7 п.п.",
    note: "Наибольшая xG-разность выборки. Модель чуть осторожнее рынка по фавориту.",
  },
  {
    id: 3616, home: "Нидерланды", away: "Марокко", time: "01:00",
    p1: 56.9, px: 25.1, p2: 18.0,
    m1: null, mx: null, m2: null,
    xg: "1.8 – 0.9", over25: null,
    odds: null,
    tag: "neutral", tagText: "коэф. не получены",
    note: "Котировки на момент снимка отсутствовали — расхождение не считаем.",
  },
] as const;

const TAG: Record<string, string> = {
  value:   "text-cyan-400 border-cyan-500/30 bg-cyan-500/10",
  watch:   "text-yellow-400 border-yellow-500/30 bg-yellow-500/10",
  neutral: "text-slate-500 border-slate-700 bg-slate-800/30",
};

export function TerminalPreview() {
  const [activeId, setActiveId] = useState<number>(MATCHES[0].id);
  const m = MATCHES.find((x) => x.id === activeId)!;
  const rows = [
    { label: "П1", p: m.p1, mk: m.m1 },
    { label: "X",  p: m.px, mk: m.mx },
    { label: "П2", p: m.p2, mk: m.m2 },
  ];
  const top = Math.max(m.p1, m.px, m.p2);

  return (
    <div className="w-full max-w-5xl mx-auto">
      <div className="rounded-2xl border border-white/[0.08] bg-[#070d18] overflow-hidden shadow-[0_0_60px_-15px_rgba(59,130,246,0.3)]">
        {/* titlebar */}
        <div className="flex items-center justify-between px-4 py-3 border-b border-white/[0.05] bg-[#0a0f1a] gap-3 flex-wrap">
          <div className="flex gap-2 shrink-0">
            <div className="w-3 h-3 rounded-full bg-slate-800 hover:bg-red-500 transition-colors" />
            <div className="w-3 h-3 rounded-full bg-slate-800 hover:bg-yellow-500 transition-colors" />
            <div className="w-3 h-3 rounded-full bg-slate-800 hover:bg-emerald-500 transition-colors" />
          </div>
          <div className="hidden sm:flex items-center gap-2 text-[10px] font-mono text-cyan-500/40">
            <Lock size={10} /> terminal.quantbet.ru
          </div>
          <div className="flex items-center gap-1.5 text-[10px] font-mono text-emerald-400/60 shrink-0">
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse" /> LIVE
          </div>
        </div>

        {/* toolbar */}
        <div className="flex gap-1 px-4 py-2 border-b border-white/[0.04] bg-[#060c17] items-center flex-wrap">
          {["Все матчи", "Расхождения", "ЛЧ", "АПЛ"].map((t, i) => (
            <button key={t}
              className={`text-[10px] font-mono px-3 py-1 rounded-full transition-colors ${
                i === 0 ? "bg-blue-600/20 text-blue-400 border border-blue-500/30"
                        : "text-slate-600 hover:text-slate-400"}`}>
              {t}
            </button>
          ))}
          <div className="ml-auto text-[10px] font-mono text-slate-700 flex items-center gap-1.5">
            <TrendingUp size={10} /> ретрейн {PROOF.retrainAt}
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-[290px_1fr] min-h-[340px]">
          {/* list */}
          <div className="border-b md:border-b-0 md:border-r border-white/[0.05]">
            <div className="px-4 py-2 border-b border-white/[0.04]">
              <span className="text-[9px] font-mono uppercase tracking-widest text-slate-600">
                FIFA World Cup · {MATCHES.length} матча
              </span>
            </div>
            {MATCHES.map((x) => (
              <button key={x.id} onClick={() => setActiveId(x.id)}
                className={`w-full text-left px-4 py-3.5 border-b border-white/[0.04] transition-colors border-l-2 ${
                  x.id === activeId ? "bg-blue-600/10 border-l-blue-500"
                                    : "hover:bg-white/[0.03] border-l-transparent"}`}>
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="text-sm font-bold text-white truncate">
                      {x.home} <span className="text-slate-600 font-normal text-xs">vs</span> {x.away}
                    </div>
                    <div className="text-[10px] font-mono text-slate-500 mt-0.5">{x.time}</div>
                  </div>
                  <ChevronRight size={14} className={x.id === activeId ? "text-blue-400 shrink-0" : "text-slate-700 shrink-0"} />
                </div>
                <span className={`inline-block mt-2 text-[10px] font-bold px-2 py-0.5 rounded-full border ${TAG[x.tag]}`}>
                  {x.tagText}
                </span>
              </button>
            ))}
            {/* locked teaser */}
            <div className="relative px-4 py-4">
              <div className="blur-[3px] opacity-40 select-none space-y-2" aria-hidden>
                <div className="text-sm font-bold text-white">Эспаньол vs Бетис</div>
                <div className="text-sm font-bold text-white">Аталанта vs Лацио</div>
              </div>
              <div className="absolute inset-0 flex items-center justify-center">
                <Link href="/register"
                      className="text-[10px] font-bold text-cyan-400 flex items-center gap-1.5 bg-[#070d18] px-3 py-1.5 rounded-full border border-cyan-500/20 hover:bg-cyan-500/10 transition-colors">
                  <Lock size={10} /> {PROOF.nLeagues} лиг после входа
                </Link>
              </div>
            </div>
          </div>

          {/* detail */}
          <div className="p-5 flex flex-col gap-4">
            <div>
              <div className="text-[10px] font-mono uppercase tracking-widest text-slate-500 mb-1">
                match_id {m.id}
              </div>
              <h4 className="text-base font-black text-white">{m.home} vs {m.away}</h4>
              <div className="text-xs font-mono text-slate-500 mt-0.5">
                Poisson xG {m.xg}{m.over25 !== null && ` · ТБ2.5 ${m.over25}%`}
              </div>
            </div>

            <div className="space-y-2.5">
              {rows.map(({ label, p, mk }) => (
                <div key={label}>
                  <div className="flex justify-between text-[10px] font-mono mb-1">
                    <span className="text-slate-400 font-bold">{label}</span>
                    <span>
                      <span className={p === top ? "text-cyan-300 font-bold" : "text-slate-300"}>{p}%</span>
                      {mk !== null && <span className="text-slate-600 ml-2">рынок {mk}%</span>}
                    </span>
                  </div>
                  <div className="relative h-1.5 bg-white/[0.05] rounded-full overflow-hidden">
                    {mk !== null && (
                      <div className="absolute inset-y-0 left-0 bg-white/[0.08] rounded-full" style={{ width: `${mk}%` }} />
                    )}
                    <div className={`absolute inset-y-0 left-0 rounded-full ${
                      p === top ? "bg-gradient-to-r from-cyan-500/80 to-blue-500/50"
                                : "bg-gradient-to-r from-slate-500/50 to-slate-600/25"}`}
                         style={{ width: `${p}%` }} />
                  </div>
                </div>
              ))}
            </div>

            <div className={`p-3 rounded-xl border text-xs ${TAG[m.tag]}`}>
              <div className="flex items-center gap-2 font-bold mb-1">
                <Zap size={11} /> {m.tagText}
              </div>
              <p className="text-slate-400 font-light leading-relaxed">{m.note}</p>
            </div>

            <div className="p-3 rounded-xl border border-white/[0.06] bg-white/[0.02]">
              <div className="flex items-center gap-2 text-[10px] font-mono uppercase tracking-widest text-blue-400 mb-2">
                <BrainCircuit size={11} /> Признаки
              </div>
              <p className="text-xs text-slate-400 leading-relaxed font-light">
                {PROOF.nFeatures} признаков. Топ по важности: Elo-разность (17.1%),
                xG-разность (15.0%), форма и отдых.
                {m.odds && ` Коэф. ${m.odds}.`}
              </p>
            </div>
          </div>
        </div>
      </div>

      <p className="text-center text-[11px] font-mono text-slate-600 mt-3">
        Реальные прогнозы модели. Снимок на {PROOF.gateRunAt}.
      </p>
    </div>
  );
}
