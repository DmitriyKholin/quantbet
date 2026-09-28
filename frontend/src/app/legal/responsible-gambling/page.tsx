import Link from 'next/link';
import { ArrowLeft, AlertTriangle } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { QbMark } from '@/components/brand/qb-mark';

export default function ResponsibleGamblingPage() {
  return (
    <div className="min-h-screen bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 relative overflow-hidden safe-container">
      <div className="absolute top-0 left-1/2 -translate-x-1/2 w-[300px] md:w-[800px] h-[300px] md:h-[600px] bg-orange-600/10 blur-[80px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen z-0"></div>

      <nav className="border-b border-white/[0.05] glass sticky top-0 z-50">
        <div className="flex items-center px-4 py-4 md:p-6 max-w-4xl mx-auto w-full gap-3 md:gap-6 min-w-0">
          <Link href="/" className="text-slate-400 hover:text-white transition-colors p-2 -ml-2 rounded-full hover:bg-white/[0.05] shrink-0">
            <ArrowLeft size={20} />
          </Link>
          <div className="h-4 w-px bg-slate-800 shrink-0"></div>
          <Link href="/" className="flex items-center gap-2 md:gap-3 group min-w-0">
            <QbMark className="w-6 h-6 md:w-8 md:h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
            <span className="text-base sm:text-lg md:text-xl font-black text-white tracking-tighter truncate">
              Quant<span className="text-blue-500">Bet</span>
            </span>
          </Link>
        </div>
      </nav>

      <main className="max-w-3xl mx-auto px-4 md:px-6 py-10 md:py-20 text-center relative z-10">
        <FadeIn direction="up">
          <div className="inline-flex justify-center items-center w-16 h-16 md:w-24 md:h-24 rounded-2xl md:rounded-[2rem] glass border-orange-500/30 mb-6 md:mb-10 shadow-lg">
            <AlertTriangle size={32} className="md:w-[40px] md:h-[40px] text-orange-400 drop-shadow-[0_0_15px_rgba(249,115,22,0.5)]" />
          </div>

          <h1 className="text-[2rem] sm:text-3xl md:text-5xl font-black tracking-tighter text-white mb-10 md:mb-14 break-words">
            Ответственная игра
          </h1>

          <div className="text-left space-y-6 md:space-y-8 text-slate-300 leading-relaxed text-sm sm:text-base md:text-lg glass border-white/[0.05] p-6 sm:p-8 md:p-14 rounded-3xl md:rounded-[3rem] premium-shadow font-light">
            <p className="text-xl md:text-2xl font-black text-white tracking-tight">
              Ставки на спорт — это деятельность с высоким уровнем риска.
            </p>
            <p>
              Хотя QuantBet предоставляет математические инструменты для поиска перевеса, сама природа спорта означает, что краткосрочные результаты абсолютно непредсказуемы (дисперсия). Вы <strong className="text-red-400 font-bold">никогда</strong> не должны ставить деньги, которые не можете позволить себе потерять.
            </p>

            <ul className="space-y-4 md:space-y-5 mt-6 md:mt-8">
              <li className="flex gap-4 md:gap-5 items-start">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-blue-500 mt-2 md:mt-2.5 shrink-0 shadow-[0_0_10px_rgba(59,130,246,0.8)]"></div>
                Относитесь к ставкам как к развлечению или высокорисковым инвестициям, а не как к надежному источнику дохода.
              </li>
              <li className="flex gap-4 md:gap-5 items-start">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-blue-500 mt-2 md:mt-2.5 shrink-0 shadow-[0_0_10px_rgba(59,130,246,0.8)]"></div>
                Всегда строго соблюдайте банкролл-менеджмент (например, дробный критерий Келли).
              </li>
              <li className="flex gap-4 md:gap-5 items-start">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-blue-500 mt-2 md:mt-2.5 shrink-0 shadow-[0_0_10px_rgba(59,130,246,0.8)]"></div>
                Никогда не пытайтесь отыграться. Примите дисперсию как часть процесса.
              </li>
              <li className="flex gap-4 md:gap-5 items-start">
                <div className="w-1.5 h-1.5 md:w-2 md:h-2 rounded-full bg-red-500 mt-2 md:mt-2.5 shrink-0 shadow-[0_0_10px_rgba(239,68,68,0.8)]"></div>
                Если ставки негативно влияют на ваше психическое здоровье или финансовую стабильность, немедленно остановитесь.
              </li>
            </ul>

            <div className="mt-8 md:mt-12 p-5 sm:p-6 md:p-10 bg-black/40 border border-white/[0.05] rounded-2xl md:rounded-[2rem]">
              <h3 className="text-xl md:text-2xl font-black text-white mb-3 md:mb-4 tracking-tight">
                Нужна помощь?
              </h3>
              <p className="text-sm md:text-base text-slate-400 leading-relaxed break-words">
                Если вы чувствуете, что у вас могут быть проблемы с азартными играми, пожалуйста, обратитесь за помощью в профессиональные организации, такие как:
                <br className="hidden sm:block" />
                <br className="hidden sm:block" />
                <span className="text-lg md:text-xl inline-block translate-y-1 mt-3 sm:mt-0">🇬🇧</span>
                <a
                  href="https://www.begambleaware.org/"
                  className="text-blue-400 hover:text-blue-300 font-bold transition-colors ml-2 md:ml-3 break-all"
                  target="_blank"
                  rel="noreferrer"
                >
                  BeGambleAware.org
                </a>
              </p>
            </div>
          </div>
        </FadeIn>
      </main>
    </div>
  );
}