"use client";

import { motion } from "framer-motion";
import { ReactNode } from "react";

interface ShimmerHighlightProps {
  children: ReactNode;
  className?: string;
  shimmerColor?: string;
  duration?: number;
  delay?: number;
}

export function ShimmerHighlight({
  children,
  className = "",
  shimmerColor = "rgba(255, 255, 255, 0.1)",
  duration = 3,
  delay = 2
}: ShimmerHighlightProps) {
  return (
    <div className={`relative overflow-hidden ${className}`}>
      {children}
      <motion.div
        className="absolute inset-0 z-10 pointer-events-none"
        style={{
          background: `linear-gradient(to right, transparent 0%, ${shimmerColor} 50%, transparent 100%)`,
          transform: "skewX(-20deg)",
          width: "50%",
        }}
        animate={{
          left: ["-100%", "200%"],
        }}
        transition={{
          duration: duration,
          repeat: Infinity,
          repeatDelay: delay,
          ease: "easeInOut",
        }}
      />
    </div>
  );
}