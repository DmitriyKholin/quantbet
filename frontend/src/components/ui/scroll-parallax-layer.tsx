"use client";
import { motion, useScroll, useTransform } from "framer-motion";
import { useRef, ReactNode } from "react";
interface ScrollParallaxLayerProps {
  children?: ReactNode;
  speedX?: number;
  speedY?: number;
  rotationDrift?: number;
  className?: string;
}
export function ScrollParallaxLayer({
  children,
  speedX = 0,
  speedY = 0.1,
  rotationDrift = 0,
  className = "",
}: ScrollParallaxLayerProps) {
  const ref = useRef<HTMLDivElement>(null);
  const { scrollYProgress } = useScroll({
    target: ref,
    offset: ["start end", "end start"],
  });
  const y = useTransform(scrollYProgress, [0, 1], ["0%", `${speedY * 100}%`]);
  const x = useTransform(scrollYProgress, [0, 1], ["0%", `${speedX * 100}%`]);
  const rotate = useTransform(scrollYProgress, [0, 1], [0, rotationDrift]);

  return (
    <motion.div ref={ref} style={{ x, y, rotate }} className={className}>
      {children}
    </motion.div>
  );
}
