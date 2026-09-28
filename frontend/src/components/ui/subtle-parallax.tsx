// src/components/ui/subtle-parallax.tsx
"use client";
import { motion } from "framer-motion";
import { useRef, useState, ReactNode } from "react";

interface SubtleParallaxProps {
  children: ReactNode;
  offset?: number;
  className?: string;
}

export function SubtleParallax({ children, offset = 8, className = "" }: SubtleParallaxProps) {
  const ref = useRef<HTMLDivElement>(null);
  const [position, setPosition] = useState({ x: 0, y: 0 });

  const handleMouseMove = (e: React.MouseEvent<HTMLDivElement>) => {
    if (!ref.current) return;
    const { left, top, width, height } = ref.current.getBoundingClientRect();
    const x = (e.clientX - left - width / 2) / (width / 2);
    const y = (e.clientY - top - height / 2) / (height / 2);
    setPosition({ x: x * offset, y: y * offset });
  };

  const handleMouseLeave = () => {
    setPosition({ x: 0, y: 0 });
  };

  return (
    <motion.div
      ref={ref}
      onMouseMove={handleMouseMove}
      onMouseLeave={handleMouseLeave}
      animate={{ x: position.x, y: position.y }}
      // Ослабленная пружина: меньше жесткости, больше демпфирования,
      // чтобы hover-motion ощущался как локальная глубина и не спорил со scroll-illusion
      transition={{ type: "spring", stiffness: 100, damping: 30 }}
      className={className}
    >
      {children}
    </motion.div>
  );
}