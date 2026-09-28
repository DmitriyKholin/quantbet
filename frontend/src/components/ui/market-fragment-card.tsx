// src/components/ui/market-fragment-card.tsx
import React from "react";
import {
  Activity,
  BrainCircuit,
  Target,
  ShieldAlert,
  TrendingUp,
  Swords,
  Layers,
} from "lucide-react";

export type FragmentType =
  | "metric"
  | "match"
  | "AI"
  | "CLV"
  | "risk"
  | "market"
  | "business";

export interface MarketFragmentCardProps {
  type: FragmentType;
  label: string;
  value: string;
  highlight?: boolean;
  size?: "sm" | "md" | "lg";
  className?: string;
}

export function MarketFragmentCard({
  type,
  label,
  value,
  highlight = false,
  size = "md",
  className = "",
}: MarketFragmentCardProps) {
  const config: Record<
    FragmentType,
    {
      icon: React.ReactNode;
      colorClass: string;
      borderClass: string;
      bgClass: string;
      glowClass: string;
      gradientClass: string;
      topLineClass: string;
    }
  > = {
    metric: {
      icon: <Activity size={22} />,
      colorClass: "text-indigo-400",
      borderClass: "border-indigo-500/20",
      bgClass: "bg-indigo-500/10",
      glowClass: "shadow-[0_0_20px_rgba(99,102,241,0.15)]",
      gradientClass: "from-white to-indigo-400",
      topLineClass: "via-indigo-400",
    },
    match: {
      icon: <Swords size={22} />,
      colorClass: "text-slate-300",
      borderClass: "border-white/[0.1]",
      bgClass: "bg-white/[0.05]",
      glowClass: "shadow-[0_0_20px_rgba(255,255,255,0.05)]",
      gradientClass: "from-white to-slate-300",
      topLineClass: "via-slate-300",
    },
    AI: {
      icon: <BrainCircuit size={22} />,
      colorClass: "text-cyan-400",
      borderClass: "border-cyan-500/20",
      bgClass: "bg-cyan-500/10",
      glowClass: "shadow-[0_0_20px_rgba(34,211,238,0.2)]",
      gradientClass: "from-white to-cyan-400",
      topLineClass: "via-cyan-400",
    },
    CLV: {
      icon: <Target size={22} />,
      colorClass: "text-emerald-400",
      borderClass: "border-emerald-500/20",
      bgClass: "bg-emerald-500/10",
      glowClass: "shadow-[0_0_20px_rgba(52,211,153,0.2)]",
      gradientClass: "from-white to-emerald-400",
      topLineClass: "via-emerald-400",
    },
    risk: {
      icon: <ShieldAlert size={22} />,
      colorClass: "text-orange-400",
      borderClass: "border-orange-500/20",
      bgClass: "bg-orange-500/10",
      glowClass: "shadow-[0_0_20px_rgba(249,115,22,0.15)]",
      gradientClass: "from-white to-orange-400",
      topLineClass: "via-orange-400",
    },
    market: {
      icon: <TrendingUp size={22} />,
      colorClass: "text-blue-400",
      borderClass: "border-blue-500/20",
      bgClass: "bg-blue-500/10",
      glowClass: "shadow-[0_0_20px_rgba(59,130,246,0.2)]",
      gradientClass: "from-white to-blue-400",
      topLineClass: "via-blue-400",
    },
    business: {
      icon: <Layers size={22} />,
      colorClass: "text-white",
      borderClass: "border-white/[0.15]",
      bgClass: "bg-white/[0.08]",
      glowClass: "shadow-[0_0_20px_rgba(255,255,255,0.1)]",
      gradientClass: "from-white to-slate-200",
      topLineClass: "via-white",
    },
  };

  const style = config[type];

  return (
    <div
      className={`relative shrink-0 glass rounded-[1.5rem] transition-all duration-500 overflow-hidden group flex flex-col justify-between ${
        highlight
          ? `${style.borderClass} ${style.bgClass} ${style.glowClass}`
          : "border-white/[0.05] hover:border-white/[0.1] hover:bg-white/[0.04]"
      } ${className}`}
      // Единый фиксированный размер для всех карточек
      style={{ width: 300, height: 180 }}
    >
      <div className="absolute inset-0 bg-noise opacity-30 pointer-events-none" />
      {highlight && (
        <div
          className={`absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent ${style.topLineClass} to-transparent opacity-60`}
        />
      )}
      {/* Верхняя строка: иконка + тип */}
      <div className="relative z-10 flex justify-between items-start p-5 pb-0">
        <div
          className={`p-2.5 rounded-xl border ${style.bgClass} ${style.borderClass} ${style.colorClass}`}
        >
          {style.icon}
        </div>
        <div className="flex flex-col items-end text-right">
          <div className="text-[9px] font-black uppercase tracking-[0.2em] text-slate-500 mb-0.5">
            TYPE: {type}
          </div>
          <div className={`text-[9px] font-bold uppercase tracking-widest ${style.colorClass}`}>
            Live Data
          </div>
        </div>
      </div>
      {/* Нижняя строка: label + value */}
      <div className="relative z-10 p-5 pt-3">
        <h3 className="text-[10px] font-bold text-slate-400 mb-1.5 tracking-widest uppercase">
          {label}
        </h3>
        <div
          className={`font-black tracking-tighter leading-tight text-[1.6rem] ${
            highlight
              ? `text-transparent bg-clip-text bg-gradient-to-br ${style.gradientClass} drop-shadow-md`
              : "text-white"
          }`}
        >
          {value}
        </div>
      </div>
    </div>
  );
}