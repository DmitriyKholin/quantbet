"use client";
import { motion } from "framer-motion";

interface QbMarkProps {
  animated?: boolean;
  ambient?: boolean;
  className?: string;
  variant?: "default" | "hero";
}

export function QbMark({
  animated = false,
  ambient = false,
  className = "w-10 h-10",
  variant = "default",
}: QbMarkProps) {
  const pathVariants = {
    hidden: { pathLength: 0, opacity: 0 },
    visible: {
      pathLength: 1,
      opacity: 1,
      transition: {
        duration: 1.2,         
      },
    },
  };

  const isHero = variant === "hero";

  const ambientFilter = isHero
    ? [
        "drop-shadow(0 0 4px rgba(255,255,255,0.2))",
        "drop-shadow(0 0 18px rgba(255,255,255,0.65))",
        "drop-shadow(0 0 4px rgba(255,255,255,0.2))",
      ]
    : [
        "drop-shadow(0 0 4px rgba(59,130,246,0.3))",
        "drop-shadow(0 0 16px rgba(59,130,246,0.75))",
        "drop-shadow(0 0 4px rgba(59,130,246,0.3))",
      ];

  // Цвета градиента
  const gradientStart = isHero ? "#e0f2fe" : "#ffffff";
  const gradientMid = isHero ? "#60a5fa" : "#60a5fa";
  const gradientEnd = isHero ? "#1d4ed8" : "#3b82f6";

  // Цвет заливки буквы B
  // hero — яркий белый/голубой, default — синий с достаточной непрозрачностью
  const bFillColor = isHero ? "#bfdbfe" : "#93c5fd";

  return (
    <motion.svg
      viewBox="0 0 100 100"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      animate={
        ambient
          ? { filter: ambientFilter, opacity: [0.85, 1, 0.85] }
          : undefined
      }
      transition={
        ambient
          ? { duration: 4, repeat: Infinity, ease: [0.42, 0, 0.58, 1] }
          : { duration: 0.3 }
      }
      whileHover={{
        filter: isHero
          ? "drop-shadow(0 0 22px rgba(255,255,255,0.85))"
          : "drop-shadow(0 0 16px rgba(59,130,246,0.85))",
        scale: 1.05,
        opacity: 1,
        transition: { duration: 0.3 },
      }}
    >
      <defs>
        <linearGradient
          id={`qb-gradient-${variant}`}
          x1="0%"
          y1="0%"
          x2="100%"
          y2="100%"
        >
          <stop offset="0%" stopColor={gradientStart} />
          <stop offset="50%" stopColor={gradientMid} />
          <stop offset="100%" stopColor={gradientEnd} />
        </linearGradient>

        <filter
          id={`qb-glow-${variant}`}
          x="-50%"
          y="-50%"
          width="200%"
          height="200%"
        >
          <feGaussianBlur stdDeviation={isHero ? "6" : "3"} result="blur" />
          <feComposite in="SourceGraphic" in2="blur" operator="over" />
        </filter>
      </defs>

      {/* Буква Q — кольцо */}
      <motion.path
        d="M50 15C30.67 15 15 30.67 15 50C15 69.33 30.67 85 50 85C57.43 85 64.33 82.68 70 78.76L80 88L85 83L75.64 73.44C81.4 67.09 85 58.96 85 50C85 30.67 69.33 15 50 15ZM50 75C36.19 75 25 63.81 25 50C25 36.19 36.19 25 50 25C63.81 25 75 36.19 75 50C75 63.81 63.81 75 50 75Z"
        fill={`url(#qb-gradient-${variant})`}
        filter={`url(#qb-glow-${variant})`}
        initial={animated ? "hidden" : "visible"}
        animate="visible"
        variants={pathVariants}
      />

      {/*
        Буква B — заливка цветом (не прозрачная).
        Используем solid fill поверх, чтобы B читалась чётко.
      */}
      <motion.path
        d="M40 35H55C62 35 65 38 65 42.5C65 46 63 48.5 58 49.5C64 50.5 67 53 67 57.5C67 62 62 65 55 65H40V35ZM48 46H53C56 46 57 44.5 57 42.5C57 40.5 56 39 53 39H48V46ZM48 61H54C57 61 59 59.5 59 57.5C59 55.5 57 54 54 54H48V61Z"
        fill={bFillColor}
        initial={animated ? "hidden" : "visible"}
        animate="visible"
        variants={pathVariants}
      />
    </motion.svg>
  );
}