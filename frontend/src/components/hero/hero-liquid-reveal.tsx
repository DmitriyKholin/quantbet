"use client";

import { ReactNode } from "react";
import {
  motion,
  MotionValue,
  useMotionTemplate,
  useSpring,
  useTransform,
} from "framer-motion";

interface HeroLiquidRevealProps {
  mouseX: MotionValue<number>;
  mouseY: MotionValue<number>;
  baseScene: ReactNode;
  revealScene: ReactNode;
  className?: string;
}

export function HeroLiquidReveal({
  mouseX,
  mouseY,
  baseScene,
  revealScene,
  className = "",
}: HeroLiquidRevealProps) {
  // 1. Физика "тягучей жидкости". Увеличена масса (mass) и снижена жесткость (stiffness),
  // чтобы маска "плыла" за курсором с легкой инерцией.
  const liquidSpringConfig = { stiffness: 50, damping: 15, mass: 1.5 };

  const wobbleX = useSpring(
    useTransform(mouseX, (v) => Math.sin(v * 0.015) * 35),
    liquidSpringConfig
  );

  const wobbleY = useSpring(
    useTransform(mouseY, (v) => Math.cos(v * 0.015) * 25),
    liquidSpringConfig
  );

  const maskCenterX = useMotionTemplate`calc(${mouseX}px + ${wobbleX}px)`;
  const maskCenterY = useMotionTemplate`calc(${mouseY}px + ${wobbleY}px)`;

  // 2. Широкая эллиптическая маска (ellipse) с очень плавным затуханием.
  // Это создает эффект не жесткого фонарика, а мягко просвечивающего слоя.
  const maskImage = useMotionTemplate`radial-gradient(
    ellipse 900px 500px at ${maskCenterX} ${maskCenterY},
    rgba(0, 0, 0, 1) 0%,
    rgba(0, 0, 0, 0.95) 20%,
    rgba(0, 0, 0, 0.8) 40%,
    rgba(0, 0, 0, 0.4) 60%,
    rgba(0, 0, 0, 0.1) 80%,
    transparent 100%
  )`;

  // 3. Искажение (Distort) для эффекта преломления внутри самой "капли".
  const distortX = useSpring(useTransform(mouseX, (v) => Math.sin(v * 0.005) * -20), liquidSpringConfig);
  const distortY = useSpring(useTransform(mouseY, (v) => Math.cos(v * 0.008) * -15), liquidSpringConfig);
  const distortRotate = useSpring(useTransform(mouseX, (v) => Math.sin(v * 0.002) * 2), liquidSpringConfig);

  return (
    <div className={`absolute inset-0 overflow-hidden pointer-events-none ${className}`}>

      {/* ================= БАЗОВЫЙ СЛОЙ (Спящая сцена) ================= */}
      <div className="absolute inset-0 z-0">
        {baseScene}
      </div>

      {/* ================= АКТИВНЫЙ СЛОЙ (Жидкая маска) ================= */}
      <motion.div
        className="absolute inset-0 z-10"
        style={{
          WebkitMaskImage: maskImage,
          maskImage: maskImage,
        }}
        aria-hidden="true"
      >
        {/* Контент активной сцены (слегка увеличен и смещается для эффекта оптической линзы) */}
        <motion.div
          className="absolute inset-0"
          style={{
            x: distortX,
            y: distortY,
            rotate: distortRotate,
            scale: 1.03,
          }}
        >
          {revealScene}
        </motion.div>

        {/* Цветовой блик / Хроматическая аберрация по краям жидкой зоны */}
        <motion.div
          className="absolute inset-0 mix-blend-screen opacity-50"
          style={{
            WebkitMaskImage: maskImage,
            maskImage: maskImage,
            x: useTransform(mouseX, (v) => Math.sin(v * 0.01) * 25),
            y: useTransform(mouseY, (v) => Math.cos(v * 0.01) * 20),
          }}
        >
          <div className="absolute inset-0 bg-[radial-gradient(ellipse_700px_400px_at_center,rgba(59,130,246,0.15)_0%,rgba(34,211,238,0.05)_40%,transparent_70%)]" />
        </motion.div>
      </motion.div>

      {/* ================= ФАКТУРА (Шум поверх раскрытой области) ================= */}
      <motion.div
        className="absolute inset-0 z-20 mix-blend-overlay opacity-[0.35]"
        style={{
          WebkitMaskImage: maskImage,
          maskImage: maskImage,
          x: useTransform(mouseX, (v) => Math.sin(v * 0.005) * 8),
          y: useTransform(mouseY, (v) => Math.cos(v * 0.005) * 6),
        }}
        aria-hidden="true"
      >
        <div className="absolute inset-0 bg-noise" />
      </motion.div>

    </div>
  );
}