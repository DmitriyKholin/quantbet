"use client";
import { motion, MotionValue, useMotionTemplate } from "framer-motion";
import { ReactNode } from "react";

interface HeroWaveMaskProps {
  children: ReactNode;
  mouseX: MotionValue<number>;
  mouseY: MotionValue<number>;
  radius?: number;
  falloff?: number;
  className?: string;
}

export function HeroWaveMask({
  children,
  mouseX,
  mouseY,
  radius = 400,
  falloff = 80,
  className = ""
}: HeroWaveMaskProps) {
  // Универсальная маска для любого контента (фона, иконок, 3D-элементов)
  const maskImage = useMotionTemplate`radial-gradient(${radius}px circle at ${mouseX}px ${mouseY}px, black 20%, transparent ${falloff}%)`;

  return (
    <motion.div
      className={`absolute inset-0 pointer-events-none ${className}`}
      style={{
        WebkitMaskImage: maskImage,
        maskImage: maskImage,
      }}
      aria-hidden="true"
    >
      {children}
    </motion.div>
  );
}