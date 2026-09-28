"use client";

interface HeroQuantumHeadlineProps {
  mode: "base" | "quantum";
}

export function HeroQuantumHeadline({ mode }: HeroQuantumHeadlineProps) {
  // Идентичная структура для обоих режимов гарантирует идеальное наложение
  // при движении маски, создавая премиальный wave-эффект без двоящегося текста.
  const isQuantum = mode === "quantum";

  return (
    <div className="flex flex-col items-center text-center w-full">

      {/* Badge */}
      <div className={`inline-flex items-center gap-3 px-4 py-2 md:px-5 md:py-2.5 rounded-full border text-[9px] md:text-xs uppercase tracking-[0.2em] mb-6 md:mb-10 font-bold backdrop-blur-md transition-colors ${
        isQuantum
          ? "bg-blue-500/10 border-blue-500/30 text-cyan-400 shadow-[0_0_20px_rgba(34,211,238,0.2)]"
          : "bg-white/[0.03] border-white/[0.05] text-slate-400"
      }`}>
        <span className={`w-1.5 h-1.5 md:w-2 md:h-2 rounded-full ${
          isQuantum ? "bg-cyan-400 shadow-[0_0_10px_#22d3ee] animate-pulse" : "bg-slate-600"
        }`}></span>
        Вероятностная инфраструктура футбольного рынка
      </div>

      {/* Headline */}
      <h1 className="text-[8vw] sm:text-[3.5rem] md:text-[5rem] lg:text-[6rem] leading-[1.1] md:leading-[1.05] font-black tracking-tighter uppercase w-full max-w-6xl mx-auto">
        <span className={`block ${
          isQuantum
            ? "text-transparent bg-clip-text bg-gradient-to-r from-white to-blue-100 drop-shadow-[0_0_20px_rgba(255,255,255,0.2)]"
            : "text-slate-200"
        }`}>
          Алгоритмическая оценка
        </span>
        <span className={`block ${
          isQuantum
            ? "text-transparent bg-clip-text bg-gradient-to-r from-blue-400 to-cyan-300 drop-shadow-[0_0_30px_rgba(34,211,238,0.4)]"
            : "text-white"
        }`}>
          футбольных рынков
        </span>
        <span className={`block text-[4.5vw] sm:text-[2rem] md:text-[3rem] lg:text-[4rem] mt-2 md:mt-4 ${
          isQuantum
            ? "text-blue-300 drop-shadow-[0_0_20px_rgba(59,130,246,0.5)]"
            : "text-slate-500"
        }`}>
          через вероятности, риск и EV
        </span>
      </h1>

      {/* Subheadline */}
      <p className={`mt-6 md:mt-10 text-sm sm:text-base md:text-xl font-light max-w-4xl mx-auto leading-relaxed ${
        isQuantum
          ? "text-blue-50 drop-shadow-[0_0_15px_rgba(59,130,246,0.5)]"
          : "text-slate-400"
      }`}>
        QuantBet объединяет ML-модели, рыночные коэффициенты и AI-контекст матча, чтобы выявлять неэффективности линии, оценивать уровень неопределённости и рассчитывать <strong className={isQuantum ? "text-white font-bold drop-shadow-[0_0_10px_rgba(255,255,255,0.8)]" : "text-slate-200 font-medium"}>ожидаемую стоимость входа</strong>.
      </p>

    </div>
  );
}