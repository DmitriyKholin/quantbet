"use client";

import { motion } from "framer-motion";
import { PROOF } from "@/lib/proof-stats";

const ITEMS = [
  { label: "Бразилия — Япония",   value: "43.7 / 27.7 / 28.5" },
  { label: "Германия — Парагвай", value: "66.2 / 20.8 / 13.0" },
  { label: "Нидерланды — Марокко",value: "56.9 / 25.1 / 18.0" },
  { label: "BRIER МОДЕЛИ",        value: `${PROOF.brierModel}` },
  { label: "BRIER РЫНКА",         value: `${PROOF.brierMarket} · Pinnacle` },
  { label: "РАЗРЫВ",              value: `${PROOF.gap.toFixed(4)} (${PROOF.gapRelativePct}%)` },
  { label: "ECE СРЕДНИЙ",         value: `${PROOF.eceAvgPct}%` },
  { label: "OUT-OF-SAMPLE",       value: `${PROOF.nValidated} матчей` },
  { label: "ПРИЗНАКОВ",           value: `${PROOF.nFeatures} · Elo 17.1% · xG 15.0%` },
  { label: "ЛИГ В ВАЛИДАЦИИ",     value: `${PROOF.nLeagues}` },
  { label: "РЕТРЕЙН",             value: `ежедневно ${PROOF.retrainAt}` },
];

const DOUBLED = [...ITEMS, ...ITEMS];

function Row({ dir, dur, dot, val }: { dir: [string, string]; dur: number; dot: string; val: string }) {
  return (
    <motion.div className="flex gap-0 shrink-0"
      animate={{ x: dir }} transition={{ duration: dur, repeat: Infinity, ease: "linear" }}>
      {DOUBLED.map((it, i) => (
        <div key={i} className="flex items-center gap-3 md:gap-4 px-6 md:px-10 shrink-0">
          <span className={`w-1 h-1 rounded-full shrink-0 ${dot}`} />
          <span className="text-[9px] md:text-[11px] font-black uppercase tracking-[0.2em] text-slate-500 shrink-0">
            {it.label}
          </span>
          <span className={`text-[9px] md:text-[11px] font-mono font-bold shrink-0 ${val}`}>
            {it.value}
          </span>
        </div>
      ))}
    </motion.div>
  );
}

export function HeroScrollMarquee() {
  return (
    <div className="relative w-full overflow-hidden border-t border-b border-white/[0.05] bg-[#030712] z-40">
      <div className="absolute left-0 top-0 h-full w-16 md:w-32 bg-gradient-to-r from-[#030712] to-transparent z-10 pointer-events-none" />
      <div className="absolute right-0 top-0 h-full w-16 md:w-32 bg-gradient-to-l from-[#030712] to-transparent z-10 pointer-events-none" />
      <div className="flex overflow-hidden py-3 md:py-4 border-b border-white/[0.04]">
        <Row dir={["0%", "-50%"]} dur={32} dot="bg-blue-500/60 shadow-[0_0_6px_rgba(59,130,246,0.8)]" val="text-blue-400/80" />
      </div>
      <div className="flex overflow-hidden py-3 md:py-4">
        <Row dir={["-50%", "0%"]} dur={36} dot="bg-cyan-400/60 shadow-[0_0_6px_rgba(34,211,238,0.7)]" val="text-cyan-400/70" />
      </div>
    </div>
  );
}
