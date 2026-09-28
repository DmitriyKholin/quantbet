// src/components/ui/horizontal-scroll-illusion.tsx
"use client";
import { useRef } from "react";
import { motion, useScroll, useTransform, useSpring } from "framer-motion";
import { Target } from "lucide-react";

export interface HorizontalScrollIllusionProps {
  title?: string | React.ReactNode;
  subtitle?: string;
  foregroundItems: React.ReactNode[];
  midItems?: React.ReactNode[];
  backgroundItems: React.ReactNode[];
  footer?: React.ReactNode;
  className?: string;
}

const CARD_H = 180;

const SCALE_BG  = 0.52;
const SCALE_MID = 0.64;
const SCALE_FG  = 0.78;

const LANE_GAP = 6;

const H_BG  = Math.round(CARD_H * SCALE_BG);   // 94
const H_MID = Math.round(CARD_H * SCALE_MID);  // 115
const H_FG  = Math.round(CARD_H * SCALE_FG);   // 140

const TOP_BG  = 0;
const TOP_MID = H_BG + LANE_GAP;                     // 100
const TOP_FG  = H_BG + LANE_GAP + H_MID + LANE_GAP; // 221
const LANES_H = TOP_FG + H_FG;                       // 361

const TITLE_H = 280;

// Суммарная высота всего контента внутри sticky
const TOTAL_CONTENT_H = TITLE_H + LANES_H; // 641px

// Нижний отступ после последней дороги
const BOTTOM_PAD = 32;

// Итоговая высота секции = контент + отступ снизу
const SECTION_H = TOTAL_CONTENT_H + BOTTOM_PAD; // 673px

export function HorizontalScrollIllusion({
  title,
  subtitle,
  foregroundItems,
  midItems = [],
  backgroundItems,
  footer,
  className = "",
}: HorizontalScrollIllusionProps) {
  const containerRef = useRef<HTMLDivElement>(null);

  const { scrollYProgress } = useScroll({
    target: containerRef,
    offset: ["start start", "end end"],
  });

  const rawFg  = useTransform(scrollYProgress, [0, 1], [0, -280]);
  const rawMid = useTransform(scrollYProgress, [0, 1], [0, -160]);
  const rawBg  = useTransform(scrollYProgress, [0, 1], [0,  100]);

  const springCfg = { stiffness: 55, damping: 22, mass: 0.9 };
  const xForeground = useSpring(rawFg,  springCfg);
  const xMid        = useSpring(rawMid, springCfg);
  const xBackground = useSpring(rawBg,  springCfg);

  const opacityTitle = useTransform(scrollYProgress, [0, 0.1], [0.15, 1]);

  return (
    <>
      {/* ═══ DESKTOP ═══ */}
      <section
        ref={containerRef}
        className={`hidden md:block relative ${className}`}
        // Высота = точно по контенту, без лишнего пространства
        style={{ height: SECTION_H }}
      >
        {/*
         * sticky-блок теперь не h-screen, а ровно по высоте контента.
         * Это убирает пустое пространство: блок заканчивается сразу
         * после последней дороги.
         */}
        <div
          className="sticky top-0 w-full overflow-hidden bg-transparent border-t border-b border-white/[0.02]"
          style={{ height: SECTION_H }}
        >
          <div className="absolute inset-0 bg-grid-pattern opacity-10 z-0 pointer-events-none" />
          <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[700px] md:w-[1100px] h-[700px] md:h-[1100px] bg-blue-600/5 blur-[140px] md:blur-[180px] rounded-full pointer-events-none mix-blend-screen z-0" />

          {/* Заголовок */}
          {(title || subtitle) && (
            <motion.div
              style={{ opacity: opacityTitle }}
              className="absolute top-0 left-0 right-0 z-30 pt-14 text-center px-4"
            >
              {typeof title === "string" ? (
                <>
                  <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[10px] md:text-xs font-black uppercase tracking-widest mb-3 shadow-[0_0_15px_rgba(59,130,246,0.15)]">
                    <Target size={14} /> Live Data Scene
                  </div>
                  <h2 className="text-3xl md:text-5xl lg:text-6xl font-black text-white tracking-tighter mb-2 drop-shadow-md">
                    {title}
                  </h2>
                  {subtitle && (
                    <p className="text-slate-400 font-light text-base md:text-xl max-w-2xl mx-auto leading-relaxed">
                      {subtitle}
                    </p>
                  )}
                </>
              ) : (
                title
              )}
              {footer && <div className="mt-3">{footer}</div>}
            </motion.div>
          )}

          {/* Контейнер трёх дорог */}
          <div
            className="absolute inset-x-0 z-20"
            style={{ top: TITLE_H, height: LANES_H }}
          >
            {/* Дорога 1: background */}
            <div
              className="absolute inset-x-0 overflow-visible z-10"
              style={{ top: TOP_BG, height: H_BG }}
            >
              <motion.div
                style={{ x: xBackground }}
                className="absolute left-0 top-0 w-max opacity-50 will-change-transform"
              >
                <div
                  style={{
                    display: "flex",
                    gap: "48px",
                    paddingLeft: "8vw",
                    transform: `scale(${SCALE_BG})`,
                    transformOrigin: "left top",
                  }}
                >
                  {backgroundItems.map((item, index) => (
                    <div key={`bg-${index}`} className="shrink-0">{item}</div>
                  ))}
                </div>
              </motion.div>
            </div>

            {/* Дорога 2: mid */}
            <div
              className="absolute inset-x-0 overflow-visible z-20"
              style={{ top: TOP_MID, height: H_MID }}
            >
              <motion.div
                style={{ x: xMid }}
                className="absolute left-0 top-0 w-max opacity-80 will-change-transform"
              >
                <div
                  style={{
                    display: "flex",
                    gap: "56px",
                    paddingLeft: "8vw",
                    transform: `scale(${SCALE_MID})`,
                    transformOrigin: "left top",
                  }}
                >
                  {midItems.map((item, index) => (
                    <div key={`mid-${index}`} className="shrink-0">{item}</div>
                  ))}
                </div>
              </motion.div>
            </div>

            {/* Дорога 3: foreground */}
            <div
              className="absolute inset-x-0 overflow-visible z-30"
              style={{ top: TOP_FG, height: H_FG }}
            >
              <motion.div
                style={{ x: xForeground }}
                className="absolute left-0 top-0 w-max will-change-transform"
              >
                <div
                  style={{
                    display: "flex",
                    gap: "64px",
                    paddingLeft: "8vw",
                    transform: `scale(${SCALE_FG})`,
                    transformOrigin: "left top",
                  }}
                >
                  {foregroundItems.map((item, index) => (
                    <div key={`fg-${index}`} className="shrink-0">{item}</div>
                  ))}
                </div>
              </motion.div>
            </div>
          </div>
        </div>
      </section>

      {/* ═══ MOBILE ═══ */}
      <section
        className={`md:hidden relative w-full py-8 overflow-hidden bg-transparent border-t border-b border-white/[0.02] ${className}`}
      >
        <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[300px] h-[300px] bg-blue-600/10 blur-[80px] rounded-full pointer-events-none mix-blend-screen z-0" />
        <div className="absolute inset-0 bg-grid-pattern opacity-10 z-0 pointer-events-none" />

        {(title || subtitle) && (
          <div className="text-center px-4 w-full z-30 relative mb-6">
            {typeof title === "string" ? (
              <>
                <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-[10px] font-black uppercase tracking-widest mb-4 shadow-[0_0_15px_rgba(59,130,246,0.15)]">
                  <Target size={14} /> Live Data Scene
                </div>
                <h2 className="text-3xl font-black text-white tracking-tighter mb-3 drop-shadow-md">
                  {title}
                </h2>
                {subtitle && (
                  <p className="text-slate-400 font-light text-base leading-relaxed">
                    {subtitle}
                  </p>
                )}
              </>
            ) : (
              title
            )}
          </div>
        )}

        {footer && (
          <div className="mb-6 relative z-20 w-full pointer-events-none px-4">{footer}</div>
        )}

        <div className="relative z-10 w-full opacity-60 saturate-[0.8] mb-3">
          <div className="flex gap-4 overflow-x-auto snap-x snap-mandatory px-6 pb-4 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
            {backgroundItems.map((item, index) => (
              <div key={`mob-bg-${index}`} className="shrink-0 snap-center w-[80vw] max-w-[300px]">
                {item}
              </div>
            ))}
          </div>
        </div>

        {midItems.length > 0 && (
          <div className="relative z-[15] w-full mb-3 opacity-80">
            <div className="flex gap-4 overflow-x-auto snap-x snap-mandatory px-6 pb-4 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
              {midItems.map((item, index) => (
                <div key={`mob-mid-${index}`} className="shrink-0 snap-center w-[80vw] max-w-[300px]">
                  {item}
                </div>
              ))}
            </div>
          </div>
        )}

        <div className="relative z-20 w-full mb-2">
          <div className="flex gap-4 overflow-x-auto snap-x snap-mandatory px-6 pb-4 [&::-webkit-scrollbar]:hidden [-ms-overflow-style:none] [scrollbar-width:none]">
            {foregroundItems.map((item, index) => (
              <div key={`mob-fg-${index}`} className="shrink-0 snap-center w-[80vw] max-w-[300px]">
                {item}
              </div>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}