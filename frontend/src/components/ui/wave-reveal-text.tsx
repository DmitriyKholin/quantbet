"use client";
import { motion, MotionValue, useMotionTemplate } from "framer-motion";
import { ReactNode, useEffect, useState } from "react";

interface WaveRevealTextProps {
  children: ReactNode;
  mouseX: MotionValue<number>;
  mouseY: MotionValue<number>;
  radius?: number;
  falloff?: number;
  baseClassName?: string;
  accentClassName?: string;
  className?: string;
}

export function WaveRevealText({
  children,
  mouseX,
  mouseY,
  radius = 400,
  falloff = 80,
  baseClassName = "",
  accentClassName = "",
  className = "",
}: WaveRevealTextProps) {
  const [isTouch, setIsTouch] = useState(false);

  useEffect(() => {
    // Определяем устройства без мыши (мобилки, планшеты), чтобы отключить маску
    if (typeof window !== "undefined") {
      setIsTouch(window.matchMedia("(hover: none)").matches);
    }
  }, []);

  // ИСХОДНАЯ ПРОБЛЕМА: Был круглый прожектор.
  // РЕШЕНИЕ: Используем ellipse. Ширина эллипса больше высоты (radius * 1.8 к radius * 0.7),
  // что создает эффект широкой светящейся "волны", скользящей по тексту.
  const maskImage = useMotionTemplate`radial-gradient(ellipse ${radius * 1.8}px ${radius * 0.7}px at ${mouseX}px ${mouseY}px, black 15%, transparent ${falloff}%)`;

  return (
    <div className={`relative w-full ${className}`}>
      {/* Базовый слой: матовое состояние */}
      <div className={`w-full ${baseClassName}`}>
        {children}
      </div>

      {/* Акцентный слой: наложен строго поверх. */}
      <motion.div
        className={`absolute top-0 left-0 w-full h-full pointer-events-none ${accentClassName}`}
        style={
          isTouch
            ? {} // Планшет/Мобайл: маска отключена, показываем красивый светящийся текст целиком
            : { WebkitMaskImage: maskImage, maskImage: maskImage } // Десктоп: волна
        }
        aria-hidden="true"
      >
        {children}
      </motion.div>
    </div>
  );
}