"use client";
import { useScroll, useTransform } from "framer-motion";
import type { RefObject } from "react";

export function useHeroScrollStage(containerRef: RefObject<HTMLElement | null>) {
  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end start"],
  });

  // Более плавное схлопывание:
  // hero дольше остаётся читаемым и визуально сильным,
  // не исчезает слишком резко в самом начале скролла.
  const wrapperScale = useTransform(scrollYProgress, [0, 0.5], [1, 0.84]);
  const wrapperY = useTransform(scrollYProgress, [0, 0.5], [0, -90]);
  const wrapperOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0.55]);

  const coreScale = useTransform(scrollYProgress, [0, 0.5], [1, 0.72]);
  const coreOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0.3]);

  const headlineY = useTransform(scrollYProgress, [0, 0.5], [0, -56]);
  const headlineOpacity = useTransform(scrollYProgress, [0, 0.5], [1, 0.28]);

  return {
    wrapperStyles: { scale: wrapperScale, y: wrapperY, opacity: wrapperOpacity },
    coreStyles: { scale: coreScale, opacity: coreOpacity },
    headlineStyles: { y: headlineY, opacity: headlineOpacity },
  };
}
