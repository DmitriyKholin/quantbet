import Link from 'next/link';
import { Mail, ShieldCheck } from 'lucide-react';
import { QbMark } from '@/components/brand/qb-mark';

interface SeoPageLayoutProps {
  badge?: string;
  title: string;
  description: string;
  children: React.ReactNode;
}

export function SeoPageLayout({
  badge,
  title,
  description,
  children,
}: SeoPageLayoutProps) {
  return (
    <div className="min-h-screen flex flex-col bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 overflow-x-hidden safe-container">
      <nav className="fixed top-0 left-0 w-full z-50 glass border-b-0 border-white/[0.05]">
        <div className="flex justify-between items-center px-4 py-3 md:p-6 max-w-7xl mx-auto w-full relative gap-3">
          <Link href="/" className="flex-1 min-w-0 flex items-center">
            <span className="text-lg sm:text-xl md:text-2xl font-black text-white tracking-tighter hover:text-blue-400 transition-colors duration-300 truncate">
              Quant<span className="text-blue-500">Bet</span>
            </span>
          </Link>

          <div className="absolute left-1/2 -translate-x-1/2 hidden sm:block">
            <Link href="/" className="block hover-logo-neon transition-all duration-300">
              <QbMark animated ambient className="w-8 h-8 md:w-10 md:h-10" />
            </Link>
          </div>

          <div className="flex-1 flex items-center justify-end gap-2 sm:gap-3 md:gap-6 min-w-0">
            <Link
              href="/breakdowns"
              className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block"
            >
              Разборы
            </Link>
            <Link
              href="/pricing"
              className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block"
            >
              Тарифы
            </Link>
            <Link
              href="/faq"
              className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block"
            >
              База знаний
            </Link>
            <div className="h-4 w-px bg-slate-800 hidden lg:block"></div>
            <Link
              href="/login"
              className="text-slate-300 hover:text-white font-medium text-xs sm:text-sm transition-colors whitespace-nowrap"
            >
              Войти
            </Link>
            <Link
              href="/register"
              className="bg-white text-slate-950 hover:bg-slate-200 font-bold px-3 py-1.5 sm:px-4 sm:py-2 md:px-5 md:py-2.5 rounded-full transition-all text-[11px] sm:text-xs md:text-sm shadow-[0_0_20px_rgba(255,255,255,0.15)] hover:shadow-[0_0_30px_rgba(255,255,255,0.3)] hover:-translate-y-0.5 duration-300 whitespace-nowrap"
            >
              Регистрация
            </Link>
          </div>
        </div>
      </nav>

      <main className="flex-1 max-w-5xl mx-auto w-full px-4 sm:px-5 md:px-6 pt-28 sm:pt-32 md:pt-40 pb-14 md:pb-20 relative">
        <div className="absolute top-[8%] md:top-[20%] left-1/2 -translate-x-1/2 w-[260px] sm:w-[360px] md:w-[700px] h-[260px] sm:h-[360px] md:h-[700px] bg-blue-600/5 blur-[70px] sm:blur-[90px] md:blur-[150px] rounded-full pointer-events-none mix-blend-screen"></div>

        <section className="text-center mb-10 sm:mb-12 md:mb-16 relative z-10">
          {badge && (
            <div className="inline-flex items-center justify-center gap-2 px-3 py-1 md:px-4 md:py-1.5 rounded-full bg-white/[0.03] border border-white/[0.05] text-blue-400 font-bold text-[9px] sm:text-[10px] md:text-xs uppercase tracking-[0.16em] sm:tracking-[0.2em] mb-5 sm:mb-6 md:mb-8 backdrop-blur-md max-w-full break-words">
              {badge}
            </div>
          )}
          <h1 className="text-[2rem] sm:text-4xl md:text-[4.5rem] font-black mb-4 md:mb-6 tracking-tighter leading-[1.05] sm:leading-tight text-white text-balance break-words">
            {title}
          </h1>
          <p className="text-slate-400 text-sm sm:text-base md:text-xl max-w-3xl mx-auto font-light leading-relaxed text-balance">
            {description}
          </p>
        </section>

        <div className="relative z-10 space-y-5 sm:space-y-6 md:space-y-8">
          {children}
        </div>
      </main>

      <footer className="border-t border-white/[0.05] bg-[#030712] pt-14 md:pt-24 pb-8 md:pb-12 px-4 sm:px-6 mt-auto w-full relative">
        <div className="max-w-7xl mx-auto grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-12 gap-8 sm:gap-10 md:gap-12 mb-10 md:mb-16 relative z-10">
          <div className="sm:col-span-2 lg:col-span-5">
            <Link href="/" className="flex items-center gap-3 mb-6 md:mb-8 group w-max max-w-full">
              <QbMark className="w-8 h-8 group-hover:scale-110 transition-transform duration-500 shrink-0" />
              <span className="text-xl sm:text-2xl font-black text-white tracking-tighter">
                Quant<span className="text-blue-500">Bet</span>
              </span>
            </Link>
            <p className="text-slate-400 text-sm sm:text-base md:text-lg mb-6 md:mb-10 max-w-sm leading-relaxed font-light">
              Аналитическая платформа для AI-анализа матчей, вероятностных сценариев, интерпретации футбольных данных и мониторинга динамики событий.
            </p>
            <a
              href="mailto:support@quantbet.ru"
              className="inline-flex max-w-full items-center gap-3 px-4 py-3 md:px-6 md:py-3 rounded-xl glass text-slate-300 hover:text-white hover:border-white/[0.1] transition-all font-medium group text-sm md:text-base break-all"
            >
              <Mail size={18} className="text-blue-400 group-hover:scale-110 transition-transform shrink-0" />
              support@quantbet.ru
            </a>
          </div>

          <div className="lg:col-span-2 lg:col-start-7">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Разделы</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/features/value-bets" className="hover:text-blue-400 transition-colors">Model Signals</Link></li>
              <li><Link href="/features/clv-tracking" className="hover:text-blue-400 transition-colors">Market Tracking</Link></li>
              <li><Link href="/features/ai-match-analysis" className="hover:text-blue-400 transition-colors">AI Match Analysis</Link></li>
              <li><Link href="/features/backtesting" className="hover:text-blue-400 transition-colors">Backtesting</Link></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Материалы</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/guides/what-is-value-betting" className="hover:text-blue-400 transition-colors">Модельный подход</Link></li>
              <li><Link href="/guides/implied-probability" className="hover:text-blue-400 transition-colors">Вероятностный разбор</Link></li>
              <li><Link href="/guides/closing-line-value" className="hover:text-blue-400 transition-colors">Рыночная динамика</Link></li>
              <li><Link href="/guides/betting-edge" className="hover:text-blue-400 transition-colors">Сравнение оценок</Link></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Legal</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/legal/terms" className="hover:text-blue-400 transition-colors">Соглашение</Link></li>
              <li><Link href="/legal/privacy" className="hover:text-blue-400 transition-colors">Конфиденциальность</Link></li>
              <li>
                <Link
                  href="/legal/responsible-gambling"
                  className="text-orange-400 hover:text-orange-300 transition-colors flex items-center gap-2"
                >
                  <ShieldCheck size={14} className="shrink-0" />
                  Ответственная игра
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 md:pt-8 border-t border-white/[0.05] flex flex-col lg:flex-row items-center justify-between gap-4 text-xs md:text-sm text-slate-500 font-medium relative z-10">
          <div className="text-center lg:text-left">&copy; {new Date().getFullYear()} QuantBet. Все права защищены.</div>
          <div className="text-center lg:text-right max-w-md font-light">
            QuantBet — это сервис статистического анализа и интерпретации спортивных данных, а не букмекерская контора. Ставки сопряжены с риском.
          </div>
        </div>
      </footer>
    </div>
  );
}
