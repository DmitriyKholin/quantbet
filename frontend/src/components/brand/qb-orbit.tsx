"use client";
import {
  motion,
  MotionValue,
  useTransform,
  useMotionValue,
} from "framer-motion";
import { useEffect, useState } from "react";
import { QbMark } from "./qb-mark";

interface Particle {
  id: number;
  size: number;
  radius: number;
  speed: number;
  reverse: boolean;
  color: string;
  glow: string;
  delay: number;
}

interface QbOrbitProps {
  mouseX?: MotionValue<number>;
  mouseY?: MotionValue<number>;
}

export function QbOrbit({ mouseX, mouseY }: QbOrbitProps) {
  const [particles, setParticles] = useState<Particle[]>([]);

  const defaultMouseX = useMotionValue(
    typeof window !== "undefined" ? window.innerWidth / 2 : 960
  );
  const defaultMouseY = useMotionValue(
    typeof window !== "undefined" ? window.innerHeight / 2 : 540
  );
  const activeMouseX = mouseX || defaultMouseX;
  const activeMouseY = mouseY || defaultMouseY;

  const xOffset = useTransform(activeMouseX, [0, 1920], [-15, 15]);
  const yOffset = useTransform(activeMouseY, [0, 1080], [-15, 15]);

  useEffect(() => {
    const palette = [
      { color: "#60a5fa", glow: "rgba(96,165,250,1)" },
      { color: "#22d3ee", glow: "rgba(34,211,238,1)" },
      { color: "#a78bfa", glow: "rgba(167,139,250,1)" },
      { color: "#34d399", glow: "rgba(52,211,153,0.9)" },
      { color: "#f472b6", glow: "rgba(244,114,182,0.85)" },
      { color: "#fbbf24", glow: "rgba(251,191,36,0.85)" },
      { color: "#818cf8", glow: "rgba(129,140,248,0.9)" },
      { color: "#38bdf8", glow: "rgba(56,189,248,0.9)" },
    ];

    const generated: Particle[] = Array.from({ length: 40 }).map((_, i) => {
      const c = palette[i % palette.length];
      return {
        id: i,
        size: Math.random() * 3.5 + 1.5,
        radius: 100 + Math.random() * 180,
        speed: 6 + Math.random() * 18,
        reverse: Math.random() > 0.5,
        color: c.color,
        glow: c.glow,
        delay: -(Math.random() * 15),
      };
    });
    setParticles(generated);
  }, []);

  const renderRing = (
    radius: number,
    duration: number,
    reverse: boolean,
    borderColor: string,
    satellites: Array<{ color: string; glow: string; size: number; angleOffset: number }>
  ) => {
    const d = radius * 2;
    return (
      <motion.div
        animate={{ rotate: reverse ? -360 : 360 }}
        transition={{ duration, repeat: Infinity, ease: "linear" }}
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          width: `${d}px`,
          height: `${d}px`,
          marginTop: `-${radius}px`,
          marginLeft: `-${radius}px`,
          borderRadius: "50%",
          border: `1px solid ${borderColor}`,
        }}
      >
        {satellites.map((sat, idx) => (
          <div
            key={idx}
            style={{
              position: "absolute",
              inset: 0,
              borderRadius: "50%",
              transform: `rotate(${sat.angleOffset}deg)`,
            }}
          >
            <div
              style={{
                position: "absolute",
                top: 0,
                left: "50%",
                width: `${sat.size}px`,
                height: `${sat.size}px`,
                marginLeft: `-${sat.size / 2}px`,
                marginTop: `-${sat.size / 2}px`,
                borderRadius: "50%",
                background: sat.color,
                boxShadow: `0 0 ${sat.size * 3}px ${sat.size}px ${sat.glow}`,
              }}
            />
          </div>
        ))}
      </motion.div>
    );
  };

  return (
    <motion.div
      style={{
        x: xOffset,
        y: yOffset,
        width: "660px",
        height: "660px",
        position: "relative",
      }}
      className="pointer-events-none select-none"
    >
      {/* ── Фоновые свечения ── */}
      <motion.div
        animate={{ scale: [1, 1.2, 1], opacity: [0.2, 0.45, 0.2] }}
        transition={{ duration: 4.5, repeat: Infinity, ease: "easeInOut" }}
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          width: "280px",
          height: "280px",
          transform: "translate(-50%, -50%)",
          borderRadius: "50%",
          background: "rgba(59,130,246,0.35)",
          filter: "blur(80px)",
          mixBlendMode: "screen",
        }}
      />
      <motion.div
        animate={{ scale: [1, 1.1, 1], opacity: [0.15, 0.35, 0.15] }}
        transition={{
          duration: 6,
          repeat: Infinity,
          ease: "easeInOut",
          delay: 1.5,
        }}
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          width: "160px",
          height: "160px",
          transform: "translate(-50%, -50%)",
          borderRadius: "50%",
          background: "rgba(34,211,238,0.35)",
          filter: "blur(50px)",
          mixBlendMode: "screen",
        }}
      />

      {/* ── Кольцо 1 — r=180 ── */}
      {renderRing(180, 30, false, "rgba(96,165,250,0.2)", [
        {
          color: "#93c5fd",
          glow: "rgba(147,197,253,0.9)",
          size: 8,
          angleOffset: 0,
        },
      ])}

      {/* ── Кольцо 2 — r=230 ── */}
      {renderRing(230, 45, true, "rgba(34,211,238,0.15)", [
        {
          color: "#67e8f9",
          glow: "rgba(103,232,249,0.9)",
          size: 6,
          angleOffset: 0,
        },
        {
          color: "#c4b5fd",
          glow: "rgba(196,181,253,0.9)",
          size: 6,
          angleOffset: 140,
        },
      ])}

      {/* ── Кольцо 3 — r=290 ── */}
      {renderRing(290, 60, false, "rgba(129,140,248,0.12)", [
        {
          color: "#a5b4fc",
          glow: "rgba(165,180,252,0.9)",
          size: 5,
          angleOffset: 0,
        },
      ])}

      {/* ── Квантовые частицы на круговых орбитах ── */}
      {particles.map((p) => {
        const d = p.radius * 2;
        return (
          <motion.div
            key={p.id}
            animate={{ rotate: p.reverse ? -360 : 360 }}
            transition={{
              duration: p.speed,
              repeat: Infinity,
              ease: "linear",
              delay: p.delay,
            }}
            style={{
              position: "absolute",
              top: "50%",
              left: "50%",
              width: `${d}px`,
              height: `${d}px`,
              marginTop: `-${p.radius}px`,
              marginLeft: `-${p.radius}px`,
            }}
          >
            <motion.div
              animate={{
                opacity: [0.1, 1, 0.1],
                scale: [0.4, 1.5, 0.4],
              }}
              transition={{
                duration: p.speed * 0.55,
                repeat: Infinity,
                ease: "easeInOut",
                delay: Math.abs(p.delay) * 0.3,
              }}
              style={{
                position: "absolute",
                top: "0px",
                left: "50%",
                width: `${p.size}px`,
                height: `${p.size}px`,
                marginLeft: `-${p.size / 2}px`,
                marginTop: `-${p.size / 2}px`,
                borderRadius: "50%",
                background: p.color,
                boxShadow: `0 0 ${p.size * 3}px ${p.size}px ${p.glow}`,
              }}
            />
          </motion.div>
        );
      })}

      {/* ── QB логотип — строго в центре, БЕЗ маленьких колец вокруг ── */}
      <div
        style={{
          position: "absolute",
          top: "50%",
          left: "50%",
          transform: "translate(-50%, -50%)",
          zIndex: 20,
        }}
      >
        {/* QB лого с пульсацией */}
        <motion.div
          animate={{
            filter: [
              "drop-shadow(0 0 8px rgba(96,165,250,0.5))",
              "drop-shadow(0 0 32px rgba(34,211,238,0.95)) drop-shadow(0 0 60px rgba(59,130,246,0.5))",
              "drop-shadow(0 0 8px rgba(96,165,250,0.5))",
            ],
            scale: [1, 1.07, 1],
          }}
          transition={{ duration: 3.5, repeat: Infinity, ease: "easeInOut" }}
        >
          <QbMark
            animated
            variant="hero"
            className="w-28 h-28 md:w-36 md:h-36"
          />
        </motion.div>
      </div>
    </motion.div>
  );
}