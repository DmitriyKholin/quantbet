"use client";
import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { QbLoader } from "../brand/qb-loader";

export function GlobalLoader() {
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    // Оптимизация UX: показываем длинный лоадер только 1 раз за сессию
    const hasLoaded = sessionStorage.getItem('qb_core_loaded');

    if (hasLoaded) {
      setIsLoading(false);
      return;
    }

    const timer = setTimeout(() => {
      sessionStorage.setItem('qb_core_loaded', 'true');
      setIsLoading(false);
    }, 600); // Сокращено: бренд-момент без потери конверсии

    return () => clearTimeout(timer);
  }, []);

  return (
    <AnimatePresence>
      {isLoading && (
        <motion.div
          initial={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          // Вторая фаза: overlay начинает исчезать с задержкой 0.35s (после внутреннего контента)
          transition={{ duration: 0.6, ease: "easeInOut", delay: 0.35 }}
          className="fixed inset-0 z-[9999] bg-[#030712] flex items-center justify-center"
        >
          {/* Background Elements - добавлены transform-gpu для аппаратного ускорения */}
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[600px] h-[600px] bg-blue-600/10 blur-[150px] rounded-full mix-blend-screen pointer-events-none transform-gpu"></div>

          <motion.div
            // Первая фаза: внутренний QbLoader уходит первым, уменьшаясь и размываясь
            exit={{ opacity: 0, scale: 0.9, filter: "blur(10px)" }}
            transition={{ duration: 0.35, ease: "easeOut" }}
          >
            <QbLoader text="Загрузка модели…" />
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}