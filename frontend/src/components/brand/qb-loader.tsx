"use client";
import { motion } from "framer-motion";
import { QbMark } from "./qb-mark";

interface QbLoaderProps {
  text?: string;
  className?: string;
}

export function QbLoader({ text = "Инициализация...", className = "" }: QbLoaderProps) {
  return (
    <div className={`flex flex-col items-center justify-center ${className}`}>
      <div className="relative w-32 h-32 mb-8 flex items-center justify-center">
        {/* Outer Orbital Ring — Разнофазная прозрачность и вращение */}
        <motion.div
          animate={{ rotate: 360, opacity: [0.4, 0.8, 0.4] }}
          transition={{
            rotate: { duration: 12, repeat: Infinity, ease: "linear" },
            opacity: { duration: 7, repeat: Infinity, ease: "easeInOut" }
          }}
          className="absolute inset-0 rounded-full border border-blue-500/10 border-t-blue-500/40"
        />

        {/* Inner Fast Ring — Вращение в обратную сторону с собственным ритмом пульсации */}
        <motion.div
          animate={{ rotate: -360, opacity: [0.3, 0.7, 0.3] }}
          transition={{
            rotate: { duration: 8, repeat: Infinity, ease: "linear" },
            opacity: { duration: 5, repeat: Infinity, ease: "easeInOut", delay: 1 }
          }}
          className="absolute inset-4 rounded-full border border-indigo-500/10 border-b-indigo-400/50"
        />

        {/* Secondary Shimmer Ring — Более живое, "дышащее" свечение, не слишком яркое */}
        <motion.div
          animate={{ rotate: 360, scale: [0.98, 1.03, 0.98], opacity: [0.2, 0.5, 0.2] }}
          transition={{
            rotate: { duration: 15, repeat: Infinity, ease: "linear" },
            scale: { duration: 4, repeat: Infinity, ease: "easeInOut" },
            opacity: { duration: 6, repeat: Infinity, ease: "easeInOut", delay: 2 }
          }}
          className="absolute inset-2 rounded-full border border-transparent border-l-cyan-400/20"
        />

        {/* Glow behind the mark — Мягкий фон, не перебивающий кольца */}
        <motion.div
          animate={{ scale: [1, 1.05, 1], opacity: [0.3, 0.5, 0.3] }}
          transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
          className="absolute inset-8 bg-blue-500/20 blur-xl rounded-full"
        />

        {/* Core Brand Mark */}
        <div className="relative z-10">
          <QbMark animated className="w-12 h-12" />
        </div>
      </div>

      <motion.div
        animate={{ opacity: [0.6, 1, 0.6] }}
        transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
        className="flex flex-col items-center"
      >
        <div className="text-sm font-black text-white tracking-tighter uppercase mb-1">
          QuantBet System
        </div>

        {/* Text with secondary shimmer effect */}
        <div className="text-[10px] font-bold text-blue-400 uppercase tracking-[0.2em] relative overflow-hidden px-2 py-0.5">
          <motion.div
            animate={{ x: ["-100%", "300%"] }}
            transition={{ duration: 2.5, repeat: Infinity, ease: "easeInOut", repeatDelay: 0.5 }}
            className="absolute inset-0 w-full bg-gradient-to-r from-transparent via-white/20 to-transparent skew-x-[-20deg]"
          />
          <span className="relative z-10">{text}</span>
        </div>
      </motion.div>
    </div>
  );
}