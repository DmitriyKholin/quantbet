"use client";

import { motion, MotionValue, useTransform } from "framer-motion";
import { FadeIn } from "../ui/fade-in";
import { PROOF } from "@/lib/proof-stats";

interface HeroWaveHeadlineProps {
  mouseX: MotionValue<number>;
  mouseY: MotionValue<number>;
}

export function HeroWaveHeadline({ mouseX, mouseY }: HeroWaveHeadlineProps) {
  const px = useTransform(mouseX, [0, 1600], [12, -12]);
  const py = useTransform(mouseY, [0, 900], [8, -8]);

  return (
    <div className="relative z-10 mx-auto flex w-full max-w-6xl flex-col items-center px-4 text-center">

      <FadeIn delay={0.12} duration={0.8} mode="blur">
        <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-white/[0.07] bg-white/[0.03] px-3.5 py-1.5 backdrop-blur-md md:mb-9">
          <motion.span
            animate={{
              backgroundColor: ["rgba(100,116,139,1)", "rgba(34,211,238,0.95)", "rgba(100,116,139,1)"],
              boxShadow: ["0 0 0px rgba(34,211,238,0)", "0 0 8px rgba(34,211,238,0.9)", "0 0 0px rgba(34,211,238,0)"],
            }}
            transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
            className="h-1.5 w-1.5 shrink-0 rounded-full"
          />
          <span className="font-mono text-[9px] uppercase tracking-[0.16em] text-slate-400 md:text-[10px]">
            {PROOF.nLeagues} лиг · ретрейн ежедневно
          </span>
        </div>
      </FadeIn>

      {/* ГЕРОЙ — слоган */}
      <motion.div style={{ x: px, y: py }} className="w-full">
        <h1 className="flex w-full flex-col items-center">
          <FadeIn mode="reveal-up" delay={0.22} duration={0.95} className="w-full">
            <motion.span
              animate={{
                textShadow: [
                  "0 0 0px rgba(255,255,255,0)",
                  "0 0 45px rgba(255,255,255,0.17), 0 0 90px rgba(59,130,246,0.13)",
                  "0 0 0px rgba(255,255,255,0)",
                ],
              }}
              transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
              className="block w-full text-center text-4xl font-black uppercase leading-[1.02] tracking-[0.01em] text-slate-100 min-[400px]:text-5xl sm:text-6xl md:text-7xl lg:text-[5.8rem]"
            >
              Точность,
            </motion.span>
          </FadeIn>

          <FadeIn mode="reveal-up" delay={0.38} duration={0.95} className="w-full">
            <motion.span
              animate={{
                textShadow: [
                  "0 0 0px rgba(147,197,253,0)",
                  "0 0 34px rgba(147,197,253,0.42), 0 0 68px rgba(59,130,246,0.24)",
                  "0 0 0px rgba(147,197,253,0)",
                ],
              }}
              transition={{ duration: 5, repeat: Infinity, ease: "easeInOut", delay: 0.8 }}
              className="mt-1.5 block w-full bg-gradient-to-r from-blue-300 via-cyan-200 to-blue-400 bg-clip-text text-center text-3xl font-black uppercase leading-[1.05] tracking-[0.01em] text-transparent min-[400px]:text-4xl sm:text-5xl md:text-6xl lg:text-[5rem] md:mt-3"
            >
              которую можно
              <br className="min-[400px]:hidden" />
              <span className="min-[400px]:ml-4"> проверить</span>
            </motion.span>
          </FadeIn>
        </h1>
      </motion.div>

      {/* Человеческая расшифровка — главное «вау» для обывателя */}
      <FadeIn delay={0.58} duration={0.9} mode="blur">
        <p className="mx-auto mt-6 max-w-2xl px-2 text-center text-sm font-light leading-relaxed text-slate-300 md:mt-9 md:text-xl">
          Когда наша модель говорит{" "}
          <span className="font-mono font-bold text-cyan-300">{PROOF.plainAnchorPct}%</span>
          {" "}— событие происходит примерно в{" "}
          <span className="font-bold text-white">
            {PROOF.plainLowPct}–{PROOF.plainHighPct} случаях из ста
          </span>.
          <span className="mt-1 block text-xs text-slate-500 md:text-sm">
            Мы измерили это на {PROOF.nValidated} матчах и показываем результат открыто.
          </span>
        </p>
      </FadeIn>

      {/* Метрики — компактной строкой, для тех кто в теме */}
      <FadeIn delay={0.72} duration={0.85} mode="blur">
        <div className="mt-7 flex flex-wrap items-stretch justify-center gap-2 md:mt-10 md:gap-3">
          {[
            { v: String(PROOF.prodBrier), l: "Brier · наш", c: "text-cyan-300" },
            { v: String(PROOF.prodMarket), l: "Brier · Pinnacle", c: "text-slate-400" },
            { v: `±${PROOF.prodEcePct}%`, l: "погрешность", c: "text-emerald-400" },
          ].map(({ v, l, c }) => (
            <div
              key={l}
              className="flex min-w-[92px] flex-col items-center gap-0.5 rounded-xl border border-white/[0.07] bg-white/[0.03] px-3.5 py-2.5 backdrop-blur-sm md:min-w-[112px] md:px-5"
            >
              <span className={`font-mono text-base font-black tracking-tight md:text-xl ${c}`}>{v}</span>
              <span className="whitespace-nowrap font-mono text-[8px] uppercase tracking-[0.14em] text-slate-500 md:text-[9px]">
                {l}
              </span>
            </div>
          ))}
        </div>
      </FadeIn>

      <FadeIn delay={0.9} duration={0.8} mode="blur">
        <motion.div
          animate={{ y: [0, 6, 0], opacity: [0.5, 0.9, 0.5] }}
          transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }}
          className="mt-7 flex flex-col items-center gap-1.5 md:mt-9"
        >
          <span className="font-mono text-[9px] uppercase tracking-[0.22em] text-cyan-400/70 md:text-[10px]">
            что это значит — ниже
          </span>
          <svg width="14" height="8" viewBox="0 0 14 8" fill="none" className="text-cyan-400/50">
            <path d="M1 1L7 7L13 1" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
          </svg>
        </motion.div>
      </FadeIn>
    </div>
  );
}
