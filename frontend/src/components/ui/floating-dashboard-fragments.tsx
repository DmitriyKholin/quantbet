// src/components/ui/floating-dashboard-fragments.tsx
"use client";
import { motion } from "framer-motion";
import { Activity, BrainCircuit, Target, TrendingUp } from "lucide-react";

export function FloatingDashboardFragments() {
  return (
    // Ограничиваем высоту строго h-[100vh], чтобы элементы оставались только в hero-зоне
    // и не накладывались/шумели в новой horizontal scene
    <div className="absolute top-0 left-0 w-full h-[100vh] pointer-events-none overflow-hidden z-0">
      {/* CLV Fragment */}
      <motion.div
        animate={{ y: [-10, 10, -10], rotate: [-1, 1, -1] }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-[15%] left-[5%] md:left-[10%] glass px-4 py-3 rounded-xl opacity-30 blur-[1.5px] scale-75 md:scale-100"
      >
        <div className="flex items-center gap-2 mb-1">
          <Target size={12} className="text-emerald-400" />
          <div className="text-[9px] text-slate-400 font-mono tracking-widest">НАЙДЕН CLV</div>
        </div>
        <div className="text-emerald-400 font-black text-sm drop-shadow-[0_0_8px_rgba(52,211,153,0.5)]">+14.2% ПЕРЕВЕС</div>
      </motion.div>
      {/* xG Matrix Fragment */}
      <motion.div
        animate={{ y: [10, -10, 10], x: [3, -3, 3] }}
        transition={{ duration: 9, repeat: Infinity, ease: "easeInOut", delay: 1 }}
        className="absolute top-[50%] right-[2%] md:right-[8%] glass p-4 rounded-2xl opacity-20 blur-[2px] transform rotate-6 scale-75 md:scale-100"
      >
        <div className="flex gap-2 items-center mb-2">
          <Activity size={12} className="text-blue-400" />
          <span className="text-[10px] text-slate-400 font-mono tracking-widest">МАТРИЦА xG</span>
        </div>
        <div className="flex flex-col gap-1.5">
          <div className="flex gap-1.5">
            <div className="w-8 h-8 bg-emerald-500/20 rounded-md border border-emerald-500/10"></div>
            <div className="w-8 h-8 bg-emerald-500/40 rounded-md border border-emerald-500/30"></div>
          </div>
          <div className="flex gap-1.5">
            <div className="w-8 h-8 bg-slate-800/50 rounded-md border border-white/[0.05]"></div>
            <div className="w-8 h-8 bg-red-500/20 rounded-md border border-red-500/10"></div>
          </div>
        </div>
      </motion.div>

      {/* AI Risk Fragment */}
      <motion.div
        animate={{ y: [-8, 15, -8], rotate: [2, -1, 2] }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut", delay: 2.5 }}
        className="absolute bottom-[20%] left-[10%] md:left-[20%] glass px-4 py-2 rounded-full opacity-40 blur-[1px] scale-75 md:scale-90"
      >
        <div className="flex items-center gap-2">
          <BrainCircuit size={14} className="text-indigo-400" />
          <span className="text-[10px] text-white font-bold tracking-widest">УРОВЕНЬ ХАОСА: 0.78</span>
        </div>
      </motion.div>
      {/* PnL Micro-chart */}
      <motion.div
        animate={{ y: [8, -8, 8] }}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut", delay: 0.5 }}
        className="absolute bottom-[10%] right-[15%] md:right-[25%] glass p-3 rounded-xl opacity-20 blur-[1.5px] transform -rotate-3 scale-75 md:scale-100"
      >
        <div className="flex items-center gap-2 mb-2">
          <TrendingUp size={12} className="text-white" />
          <span className="text-[8px] text-slate-400 font-mono tracking-widest">СИСТЕМА PNL</span>
        </div>
        <div className="flex items-end gap-1 h-8">
          <div className="w-2 h-3 bg-blue-500/30 rounded-sm"></div>
          <div className="w-2 h-5 bg-blue-500/50 rounded-sm"></div>
          <div className="w-2 h-4 bg-blue-500/40 rounded-sm"></div>
          <div className="w-2 h-8 bg-blue-500/80 rounded-sm"></div>
          <div className="w-2 h-7 bg-blue-500/60 rounded-sm"></div>
        </div>
      </motion.div>
    </div>
  );
}