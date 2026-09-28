"use client";

import { motion } from "framer-motion";

interface OrbitLinesProps {
  color?: string;
  size?: number;
  duration?: number;
  reverse?: boolean;
  className?: string;
}

export function OrbitLines({
  color = "rgba(59, 130, 246, 0.2)",
  size = 400,
  duration = 20,
  reverse = false,
  className = ""
}: OrbitLinesProps) {
  return (
    <motion.div
      animate={{ rotate: reverse ? -360 : 360 }}
      transition={{ duration, repeat: Infinity, ease: "linear" }}
      className={`absolute rounded-full border ${className}`}
      style={{
        width: size,
        height: size,
        borderColor: color,
        borderStyle: "dashed",
        borderWidth: "1px"
      }}
    />
  );
}