"use client";
import {
  motion,
  useMotionValue,
  useSpring,
  AnimatePresence,
} from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { HeroWaveHeadline } from "./hero-wave-headline";
import { useHeroScrollStage } from "./hero-scroll-stage";
import { QbMark } from "../brand/qb-mark";
import { QbOrbit } from "../brand/qb-orbit";

export function HeroWaveTransition() {
  const containerRef = useRef<HTMLDivElement>(null);
  const cursorX = useMotionValue(-1000);
  const cursorY = useMotionValue(-1000);
  const [isTouch, setIsTouch] = useState(false);
  const [isHovered, setIsHovered] = useState(false);

  const { wrapperStyles, coreStyles, headlineStyles } =
    useHeroScrollStage(containerRef);

  const springConfig = { damping: 30, stiffness: 120, mass: 0.8 };
  const mouseX = useSpring(cursorX, springConfig);
  const mouseY = useSpring(cursorY, springConfig);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const touch = window.matchMedia("(hover: none)").matches;
      setIsTouch(touch);
      cursorX.set(window.innerWidth / 2);
      cursorY.set(window.innerHeight / 2);
    }
  }, [cursorX, cursorY]);

  const handleMouseMove = (e: React.MouseEvent) => {
    if (isTouch || !containerRef.current) return;
    const rect = containerRef.current.getBoundingClientRect();
    cursorX.set(e.clientX - rect.left);
    cursorY.set(e.clientY - rect.top);
  };

  const handleMouseEnter = () => {
    if (!isTouch) setIsHovered(true);
  };

  const handleMouseLeave = () => {
    if (isTouch) return;
    setIsHovered(false);
    if (typeof window !== "undefined") {
      cursorX.set(window.innerWidth / 2);
      cursorY.set(window.innerHeight / 2);
    }
  };

  // Общие настройки переходов — медленные и плавные
  const TRANSITION_IN = {
    duration: 1.0,
    ease: [0.16, 1, 0.3, 1] as const,
  };
  const TRANSITION_OUT = {
    duration: 0.9,
    ease: [0.7, 0, 0.84, 0] as const,
  };

  // ─────────────────────────────────────────────────
  // СЦЕНА 1 — ТЕКСТОВАЯ
  // ─────────────────────────────────────────────────
  const textScene = (
    <motion.div
      key="text-scene"
      className="absolute inset-0"
      initial={{ opacity: 0, filter: "blur(0px)" }}
      animate={{ opacity: 1, filter: "blur(0px)" }}
      exit={{
        opacity: 0,
        filter: "blur(6px)",
        transition: TRANSITION_OUT,
      }}
      transition={TRANSITION_IN}
    >
      {/* Фон */}
      <div className="absolute inset-0 bg-[#030712]" />
      <div className="absolute inset-0 bg-grid-pattern opacity-[0.04]" />

      {/* Мягкое центральное свечение — "дышит" */}
      <motion.div
        animate={{
          opacity: [0.3, 0.55, 0.3],
          scale: [1, 1.06, 1],
        }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-600/[0.06] blur-[160px] rounded-full pointer-events-none mix-blend-screen"
      />

      {/* Призрачные концентрические кольца */}
      <div className="absolute inset-0 flex items-center justify-center pointer-events-none">
        {[1, 2, 3].map((i) => (
          <motion.div
            key={i}
            animate={{
              opacity: [0, 0.05, 0],
              scale: [0.85, 1.35, 1.75],
            }}
            transition={{
              duration: 5,
              repeat: Infinity,
              ease: "easeOut",
              delay: i * 1.4,
            }}
            className="absolute rounded-full border border-blue-400/25"
            style={{
              width: `${i * 200}px`,
              height: `${i * 200}px`,
            }}
          />
        ))}
      </div>

      {/* Очень слабый QB в фоне */}
      <motion.div
        animate={{ opacity: [0.04, 0.08, 0.04], scale: [1, 1.02, 1] }}
        transition={{ duration: 8, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 pointer-events-none"
      >
        <QbMark animated={false} variant="default" className="w-40 h-40 md:w-56 md:h-56" />
      </motion.div>

      {/* Основной контент — заголовок */}
      <motion.div
        style={headlineStyles}
        className="relative z-10 w-full h-full flex items-center justify-center"
      >
        <HeroWaveHeadline mouseX={mouseX} mouseY={mouseY} />
      </motion.div>
    </motion.div>
  );

  // ─────────────────────────────────────────────────
  // СЦЕНА 2 — КВАНТОВАЯ
  // ─────────────────────────────────────────────────
  const quantumScene = (
    <motion.div
      key="quantum-scene"
      className="absolute inset-0"
      initial={{ opacity: 0, filter: "blur(10px)" }}
      animate={{ opacity: 1, filter: "blur(0px)" }}
      exit={{
        opacity: 0,
        filter: "blur(8px)",
        transition: TRANSITION_OUT,
      }}
      transition={TRANSITION_IN}
    >
      {/* Фон */}
      <div className="absolute inset-0 bg-[#040c18]" />
      <div className="absolute inset-0 bg-grid-pattern opacity-[0.10]" />
      <div className="absolute inset-0 bg-noise opacity-[0.18] mix-blend-screen" />

      {/* Cyan/blue радиальное свечение */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_45%,rgba(34,211,238,0.14)_0%,rgba(59,130,246,0.10)_22%,rgba(3,7,18,0)_55%)]" />

      {/* Пульсирующие слои свечения */}
      <motion.div
        animate={{ scale: [1, 1.08, 1], opacity: [0.08, 0.15, 0.08] }}
        transition={{ duration: 5, repeat: Infinity, ease: "easeInOut" }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[1000px] h-[1000px] bg-cyan-400 blur-[200px] rounded-full pointer-events-none mix-blend-screen"
      />
      <motion.div
        animate={{ scale: [1, 1.05, 1], opacity: [0.1, 0.18, 0.1] }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut", delay: 1 }}
        className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[750px] h-[750px] bg-blue-600 blur-[160px] rounded-full pointer-events-none mix-blend-screen"
      />

      {/* Диагональные field lines */}
      <div className="absolute inset-0 opacity-[0.18] mix-blend-screen pointer-events-none">
        <div className="absolute inset-0 bg-[repeating-linear-gradient(115deg,rgba(34,211,238,0.00)_0px,rgba(34,211,238,0.00)_14px,rgba(34,211,238,0.12)_15px,rgba(34,211,238,0.00)_32px)]" />
      </div>

      {/* Концентрические field lines */}
      <div className="absolute inset-0 opacity-[0.08] mix-blend-screen pointer-events-none">
        <div className="absolute inset-0 bg-[repeating-radial-gradient(circle_at_center,rgba(59,130,246,0.18)_0px,rgba(59,130,246,0.00)_16px,rgba(59,130,246,0.00)_32px)]" />
      </div>

      {/* Liquid displacement */}
      <motion.div
        className="absolute inset-0 opacity-[0.10] mix-blend-screen pointer-events-none"
        animate={{ backgroundPosition: ["0% 0%", "100% 60%", "0% 0%"] }}
        transition={{ duration: 18, repeat: Infinity, ease: "linear" }}
        style={{
          backgroundImage:
            "radial-gradient(circle at 18% 28%, rgba(34,211,238,0.22) 0%, transparent 24%), radial-gradient(circle at 78% 38%, rgba(59,130,246,0.20) 0%, transparent 22%), radial-gradient(circle at 48% 78%, rgba(34,211,238,0.16) 0%, transparent 20%)",
          backgroundSize: "150% 150%",
        }}
      />

      {/* QB Core + Орбиты — строго по центру */}
      <motion.div
        style={coreStyles}
        className="absolute inset-0 z-0"
      >
        <motion.div
          initial={{ scale: 0.9, opacity: 0 }}
          animate={{ scale: 1, opacity: 1 }}
          transition={{ duration: 1.0, ease: [0.21, 0.47, 0.32, 0.98] }}
          className="absolute inset-0 flex items-center justify-center pointer-events-none"
        >
          {/* QbOrbit рисует кванты вокруг центра — QB лого внутри него */}
          <QbOrbit mouseX={mouseX} mouseY={mouseY} />
        </motion.div>
      </motion.div>

      {/* Подсказка */}
      <motion.div
        initial={{ opacity: 0, y: 8 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: 0.7, duration: 0.6 }}
        className="absolute bottom-32 md:bottom-24 left-1/2 -translate-x-1/2 z-20 pointer-events-none"
      >
        <motion.div
          animate={{ opacity: [0.35, 0.75, 0.35] }}
          transition={{ duration: 2.5, repeat: Infinity, ease: "easeInOut" }}
          className="text-[9px] md:text-[10px] font-mono uppercase tracking-[0.25em] text-cyan-400/70 text-center"
        >
          Ядро модели · CatBoost + Poisson
        </motion.div>
      </motion.div>
    </motion.div>
  );

  return (
    <motion.div
      ref={containerRef}
      onMouseMove={handleMouseMove}
      onMouseEnter={handleMouseEnter}
      onMouseLeave={handleMouseLeave}
      style={wrapperStyles}
      className="relative w-full min-h-[76vh] md:min-h-[86vh] flex items-center justify-center overflow-hidden bg-[#030712] origin-top cursor-default"
    >
      <AnimatePresence mode="wait">
        {!isHovered ? textScene : quantumScene}
      </AnimatePresence>

      {/* Нижний градиент-переход */}
      <div className="absolute bottom-0 w-full h-[15vh] bg-gradient-to-t from-[#030712] to-transparent z-30 pointer-events-none" />
    </motion.div>
  );
}