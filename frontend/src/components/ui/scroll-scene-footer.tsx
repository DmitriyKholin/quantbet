"use client";
import { Activity, BrainCircuit, Target } from "lucide-react";
import { motion } from "framer-motion";

export function ScrollSceneFooter() {
  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8, delay: 0.6 }}
      className="flex justify-center"
    >
      <div className="glass flex flex-wrap justify-center items-center gap-4 md:gap-8 px-6 py-3 rounded-full border-white/[0.05] bg-[#0a0f1a]/80 backdrop-blur-md shadow-[0_0_30px_rgba(0,0,0,0.5)]">
        <div className="flex items-center gap-2 md:gap-3">
          <Activity size={14} className="text-blue-400" />
          <span className="text-[10px] md:text-xs font-mono font-bold text-slate-400 uppercase tracking-widest">Live Odds Sync</span>
          <span className="w-1.5 h-1.5 rounded-full bg-blue-500 shadow-[0_0_8px_#3b82f6] animate-pulse"></span>
        </div>

        <div className="hidden md:block w-1 h-1 rounded-full bg-white/[0.1]"></div>

        <div className="flex items-center gap-2 md:gap-3">
          <BrainCircuit size={14} className="text-indigo-400" />
          <span className="text-[10px] md:text-xs font-mono font-bold text-slate-400 uppercase tracking-widest">AI Context Layer</span>
          <span className="w-1.5 h-1.5 rounded-full bg-indigo-500 shadow-[0_0_8px_#6366f1] animate-pulse" style={{ animationDelay: "0.5s" }}></span>
        </div>

        <div className="hidden md:block w-1 h-1 rounded-full bg-white/[0.1]"></div>

        <div className="flex items-center gap-2 md:gap-3">
          <Target size={14} className="text-emerald-400" />
          <span className="text-[10px] md:text-xs font-mono font-bold text-slate-400 uppercase tracking-widest">Closing Line Tracking</span>
          <span className="w-1.5 h-1.5 rounded-full bg-emerald-500 shadow-[0_0_8px_#10b981] animate-pulse" style={{ animationDelay: "1s" }}></span>
        </div>
      </div>
    </motion.div>
  );
}