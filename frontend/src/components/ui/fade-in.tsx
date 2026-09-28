"use client";
import { motion } from "framer-motion";
import { ReactNode } from "react";

interface FadeInProps {
  children: ReactNode;
  delay?: number;
  duration?: number;
  direction?: "up" | "down" | "left" | "right" | "none";
  mode?: "normal" | "blur" | "scale" | "reveal-up";
  className?: string;
}

export function FadeIn({
  children,
  delay = 0,
  duration = 0.5,
  direction = "none",
  mode = "normal",
  className = "",
}: FadeInProps) {
  // НОВЫЙ РЕЖИМ: Скрывает элемент за пределами контейнера и выкатывает его вверх
  if (mode === "reveal-up") {
    return (
      <div className={`overflow-hidden ${className}`}>
        <motion.div
          initial={{ y: "100%" }}
          whileInView={{ y: 0 }}
          viewport={{ once: true, margin: "-10%" }}
          transition={{ duration, delay, ease: [0.21, 0.47, 0.32, 0.98] }}
          className="w-full h-full"
        >
          {children}
        </motion.div>
      </div>
    );
  }

  const directions = {
    up: { y: 40, x: 0 },
    down: { y: -40, x: 0 },
    left: { x: 40, y: 0 },
    right: { x: -40, y: 0 },
    none: { x: 0, y: 0 },
  };

  const initialBase = {
    opacity: 0,
    ...directions[direction],
    filter: mode === "blur" || mode === "scale" ? "blur(12px)" : "blur(0px)",
    scale: mode === "scale" ? 0.95 : 1,
  };

  const animateBase = {
    opacity: 1,
    x: 0,
    y: 0,
    filter: "blur(0px)",
    scale: 1,
  };

  return (
    <motion.div
      initial={initialBase}
      whileInView={animateBase}
      viewport={{ once: true, margin: "-10%" }}
      transition={{ duration, delay, ease: [0.21, 0.47, 0.32, 0.98] }}
      className={className}
    >
      {children}
    </motion.div>
  );
}