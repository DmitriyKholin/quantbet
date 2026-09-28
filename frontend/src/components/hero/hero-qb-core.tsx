"use client";

import { MotionValue } from "framer-motion";
import { QbMark } from "../brand/qb-mark";
import { QbOrbit } from "../brand/qb-orbit";
import { HeroLiquidReveal } from "./hero-liquid-reveal";

interface HeroQbCoreProps {
  mouseX: MotionValue<number>;
  mouseY: MotionValue<number>;
}

export function HeroQbCore({ mouseX, mouseY }: HeroQbCoreProps) {
  const baseScene = (
    <div className="absolute inset-0 flex items-center justify-center">
      <div className="absolute inset-0 bg-[#030712]" />
      <div className="absolute inset-0 bg-grid-pattern opacity-[0.06]" />

      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] h-[700px] bg-blue-600/[0.04] blur-[150px] rounded-full pointer-events-none" />

      <div className="opacity-[0.18] grayscale">
        <QbOrbit mouseX={mouseX} mouseY={mouseY} />
      </div>

      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 opacity-[0.10]">
        <QbMark animated={false} variant="default" className="w-32 h-32 md:w-48 md:h-48" />
      </div>
    </div>
  );

  const revealScene = (
    <div className="absolute inset-0 flex items-center justify-center">
      <div className="absolute inset-0 bg-[#07111f]" />
      <div className="absolute inset-0 bg-grid-pattern opacity-[0.12]" />
      <div className="absolute inset-0 bg-noise opacity-[0.18] mix-blend-screen" />

      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[900px] h-[900px] bg-blue-600/[0.08] blur-[160px] rounded-full pointer-events-none mix-blend-screen" />
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[520px] h-[520px] bg-cyan-400/[0.08] blur-[120px] rounded-full pointer-events-none mix-blend-screen" />

      <div className="opacity-100">
        <QbOrbit mouseX={mouseX} mouseY={mouseY} />
      </div>

      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2">
        <QbMark
          animated
          variant="hero"
          className="w-32 h-32 md:w-48 md:h-48 drop-shadow-[0_0_60px_rgba(59,130,246,0.8)]"
        />
      </div>

      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,rgba(255,255,255,0.04)_0%,transparent_45%)] mix-blend-screen" />
    </div>
  );

  return (
    <div className="absolute inset-0 flex items-center justify-center pointer-events-none overflow-hidden">
      <HeroLiquidReveal
        mouseX={mouseX}
        mouseY={mouseY}
        baseScene={baseScene}
        revealScene={revealScene}
      />
    </div>
  );
}