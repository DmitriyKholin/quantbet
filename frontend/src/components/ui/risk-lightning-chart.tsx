"use client";

import { motion } from "framer-motion";

interface RiskLightningChartProps {
  className?: string;
}

export function RiskLightningChart({
  className = "",
}: RiskLightningChartProps) {
  const points = "10,150 48,118 78,132 112,74 148,98 184,42 220,86 258,26 292,58";

  return (
    <div className={`relative w-full h-[220px] md:h-[260px] ${className}`}>
      {/* Ambient glow */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,rgba(59,130,246,0.16)_0%,rgba(34,211,238,0.08)_28%,transparent_72%)] pointer-events-none" />

      {/* Grid */}
      <svg
        className="absolute inset-0 w-full h-full opacity-40"
        viewBox="0 0 300 180"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        preserveAspectRatio="none"
      >
        {[...Array(5)].map((_, i) => {
          const y = 20 + i * 32;
          return (
            <line
              key={`h-${i}`}
              x1="0"
              y1={y}
              x2="300"
              y2={y}
              stroke="rgba(255,255,255,0.06)"
              strokeDasharray="4 6"
            />
          );
        })}

        {[...Array(6)].map((_, i) => {
          const x = 20 + i * 52;
          return (
            <line
              key={`v-${i}`}
              x1={x}
              y1="0"
              x2={x}
              y2="180"
              stroke="rgba(255,255,255,0.04)"
              strokeDasharray="4 8"
            />
          );
        })}
      </svg>

      {/* SVG chart */}
      <svg
        className="absolute inset-0 w-full h-full overflow-visible"
        viewBox="0 0 300 180"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
        preserveAspectRatio="none"
      >
        <defs>
          <linearGradient id="risk-line-gradient" x1="0" y1="180" x2="300" y2="0">
            <stop offset="0%" stopColor="#38bdf8" />
            <stop offset="45%" stopColor="#60a5fa" />
            <stop offset="70%" stopColor="#a78bfa" />
            <stop offset="100%" stopColor="#f43f5e" />
          </linearGradient>

          <linearGradient id="risk-area-gradient" x1="0" y1="0" x2="0" y2="180">
            <stop offset="0%" stopColor="rgba(96,165,250,0.30)" />
            <stop offset="55%" stopColor="rgba(59,130,246,0.10)" />
            <stop offset="100%" stopColor="rgba(59,130,246,0.00)" />
          </linearGradient>

          <filter id="risk-glow" x="-30%" y="-30%" width="160%" height="160%">
            <feGaussianBlur stdDeviation="4" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Area under line */}
        <motion.path
          d={`M 10 150 L 48 118 L 78 132 L 112 74 L 148 98 L 184 42 L 220 86 L 258 26 L 292 58 L 292 180 L 10 180 Z`}
          fill="url(#risk-area-gradient)"
          initial={{ opacity: 0.2 }}
          animate={{ opacity: [0.2, 0.38, 0.2] }}
          transition={{ duration: 3.2, repeat: Infinity, ease: "easeInOut" }}
        />

        {/* Soft glow line */}
        <motion.polyline
          points={points}
          fill="none"
          stroke="url(#risk-line-gradient)"
          strokeWidth="8"
          strokeLinecap="round"
          strokeLinejoin="round"
          filter="url(#risk-glow)"
          initial={{ pathLength: 0, opacity: 0.25 }}
          animate={{ pathLength: 1, opacity: [0.25, 0.6, 0.25] }}
          transition={{
            pathLength: { duration: 1.6, ease: "easeOut" },
            opacity: { duration: 2.8, repeat: Infinity, ease: "easeInOut" },
          }}
        />

        {/* Main lightning line */}
        <motion.polyline
          points={points}
          fill="none"
          stroke="url(#risk-line-gradient)"
          strokeWidth="3"
          strokeLinecap="round"
          strokeLinejoin="round"
          initial={{ pathLength: 0, opacity: 0.7 }}
          animate={{
            pathLength: 1,
            opacity: [0.7, 1, 0.78, 1],
          }}
          transition={{
            pathLength: { duration: 1.4, ease: "easeOut" },
            opacity: { duration: 2.4, repeat: Infinity, ease: "easeInOut" },
          }}
        />

        {/* Animated spark traveling along path */}
        <motion.circle
          r="4.5"
          fill="#ffffff"
          filter="url(#risk-glow)"
          initial={{ opacity: 0 }}
          animate={{
            opacity: [0, 1, 1, 0],
            offsetDistance: ["0%", "100%"],
          }}
          transition={{
            duration: 2.2,
            repeat: Infinity,
            ease: "easeInOut",
            repeatDelay: 0.4,
          }}
          style={{
            offsetPath: `path("M 10 150 L 48 118 L 78 132 L 112 74 L 148 98 L 184 42 L 220 86 L 258 26 L 292 58")`,
          }}
        />

        {/* Dots */}
        {[
          { cx: 48, cy: 118, delay: 0.1 },
          { cx: 112, cy: 74, delay: 0.35 },
          { cx: 184, cy: 42, delay: 0.55 },
          { cx: 258, cy: 26, delay: 0.75 },
          { cx: 292, cy: 58, delay: 0.95 },
        ].map((dot, idx) => (
          <motion.g key={idx}>
            <motion.circle
              cx={dot.cx}
              cy={dot.cy}
              r="10"
              fill="rgba(96,165,250,0.16)"
              animate={{
                scale: [0.7, 1.35, 0.7],
                opacity: [0.15, 0.4, 0.15],
              }}
              transition={{
                duration: 2.2,
                repeat: Infinity,
                ease: "easeInOut",
                delay: dot.delay,
              }}
            />
            <motion.circle
              cx={dot.cx}
              cy={dot.cy}
              r="3.2"
              fill="#e0f2fe"
              animate={{
                scale: [1, 1.18, 1],
                opacity: [0.8, 1, 0.82],
              }}
              transition={{
                duration: 1.8,
                repeat: Infinity,
                ease: "easeInOut",
                delay: dot.delay,
              }}
            />
          </motion.g>
        ))}
      </svg>

      {/* Bottom labels */}
      <div className="absolute bottom-0 left-0 right-0 flex items-end justify-between px-1 md:px-2 text-[9px] md:text-[10px] font-mono uppercase tracking-[0.18em] text-slate-500">
        <span>Noise</span>
        <span>Volatility</span>
        <span className="text-cyan-400/70">AI Risk Spike</span>
      </div>
    </div>
  );
}