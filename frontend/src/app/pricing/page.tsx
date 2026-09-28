import type { Metadata } from 'next';
import Link from 'next/link';
import { Check, X, ShieldCheck, Mail, BrainCircuit, Target, TrendingUp, LineChart, CalendarClock } from 'lucide-react';
import { FadeIn } from '@/components/ui/fade-in';
import { StaggerList, StaggerItem } from '@/components/ui/stagger-list';
import { MagneticButton } from '@/components/ui/magnetic-button';
import { QbMark } from '@/components/brand/qb-mark';
import { QbOrbit } from '@/components/brand/qb-orbit';
import { JsonLd } from '@/components/seo/json-ld';

export const metadata: Metadata = {
  title: 'Тарифы QuantBet | Цена на AI-анализ матчей и футбольную аналитику',
  description:
    'Сравните тарифы QuantBet: базовый доступ и PRO-подписку на AI-анализ матчей, модельные сигналы, расширенную аналитику, исторические сценарии и контекст футбольных событий.',
  alternates: {
    canonical: '/pricing',
  },
  openGraph: {
    title: 'Тарифы QuantBet | Цена на AI-анализ матчей и футбольную аналитику',
    description:
      'Тарифы QuantBet для пользователей, которым нужны AI-анализ матчей, расширенная футбольная аналитика, модельные сигналы и глубокий контекст событий.',
    url: '/pricing',
  },
};

const proFeatures = [
  {
    icon: <BrainCircuit size={16} className="text-blue-400" />,
    title: 'AI risk manager',
    description: 'Оценка хаоса, травм, confidence, lineup и новостного контекста.',
  },
  {
    icon: <Target size={16} className="text-emerald-400" />,
    title: 'CLV tracker',
    description: 'Системный аудит качества решений и мониторинг рыночной динамики на дистанции.',
  },
  {
    icon: <TrendingUp size={16} className="text-cyan-400" />,
    title: 'Backtest engine',
    description: 'Историческая симуляция сценариев с ключевыми метриками и кривой результатов.',
  },
  {
    icon: <LineChart size={16} className="text-violet-400" />,
    title: 'Full match analytics',
    description: 'Полный разбор матча: вероятности, расхождения модели и структурированная матрица сценариев.',
  },
  {
    icon: <CalendarClock size={16} className="text-blue-300" />,
    title: 'Upcoming match deep context',
    description: 'Глубокий AI-контекст по будущим матчам до начала основных рыночных движений.',
  },
];

export default function PricingPage() {
  const pricingSchema = {
    '@context': 'https://schema.org',
    '@type': 'Product',
    name: 'QuantBet PRO',
    description:
      'PRO-доступ к AI-анализу матчей, расширенной аналитике, историческим сценариям, мониторингу динамики и глубокому контексту футбольных событий.',
    offers: {
      '@type': 'Offer',
      price: '490',
      priceCurrency: 'RUB',
      availability: 'https://schema.org/InStock',
      url: 'https://quantbet.ru/pricing',
    },
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#030712] text-slate-50 font-sans selection:bg-blue-500/30 overflow-x-hidden safe-container">
      <JsonLd data={pricingSchema} />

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
            <Link href="/pricing" className="text-sm font-medium text-white transition-colors hidden lg:block">Тарифы</Link>
            <Link href="/faq" className="text-sm font-medium text-slate-400 hover:text-white transition-colors hidden lg:block">База знаний</Link>
            <div className="h-4 w-px bg-slate-800 hidden lg:block"></div>
            <Link href="/login" className="text-slate-300 hover:text-white font-medium text-xs sm:text-sm transition-colors whitespace-nowrap">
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

      <main className="flex-1 flex flex-col items-center pt-28 sm:pt-32 md:pt-40 pb-16 md:pb-20 px-4 relative">
        <div className="absolute top-[10%] md:top-[20%] left-1/2 -translate-x-1/2 w-[280px] sm:w-[420px] md:w-[800px] h-[280px] sm:h-[420px] md:h-[600px] bg-blue-600/10 blur-[90px] md:blur-[150px] rounded-[100%] pointer-events-none mix-blend-screen"></div>

        <FadeIn direction="up" className="text-center max-w-4xl mb-10 sm:mb-12 md:mb-20 relative z-10">
          <div className="inline-flex items-center gap-2 px-3 py-1 md:px-4 md:py-1.5 rounded-full bg-white/[0.03] border border-white/[0.05] text-blue-400 font-bold text-[10px] md:text-xs uppercase tracking-[0.2em] mb-6 md:mb-8 backdrop-blur-md">
            <ShieldCheck size={14} className="md:w-[16px] md:h-[16px]" /> Прозрачные условия
          </div>
          <h1 className="text-[2rem] sm:text-4xl md:text-[5.5rem] font-black mb-4 md:mb-6 tracking-tighter leading-[1.02] md:leading-[0.9] text-white break-words text-balance">
            Тарифы на AI-аналитику и футбольные данные
          </h1>
          <p className="text-sm sm:text-base md:text-2xl text-slate-400 leading-relaxed font-light">
            Сравните базовый и PRO-доступ к платформе для AI-анализа матчей, модельных сигналов, расширенной аналитики и глубокого контекста событий.
          </p>
        </FadeIn>

        <div className="w-full max-w-6xl mb-8 md:mb-12 relative z-10">
          <div className="glass rounded-[1.5rem] md:rounded-[2.5rem] p-6 md:p-10 border border-blue-500/20">
            <div className="flex items-center gap-2 mb-5 md:mb-6">
              <ShieldCheck size={16} className="text-blue-400" />
              <h2 className="text-lg md:text-2xl font-black text-white tracking-tight uppercase">
                Pro feature matrix
              </h2>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-4 md:gap-5">
              {proFeatures.map((feature) => (
                <div
                  key={feature.title}
                  className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4 md:p-5"
                >
                  <div className="flex items-center gap-2 mb-2">
                    {feature.icon}
                    <h3 className="text-sm md:text-base font-black text-white tracking-tight break-words">
                      {feature.title}
                    </h3>
                  </div>
                  <p className="text-xs md:text-sm text-slate-400 font-light leading-relaxed">
                    {feature.description}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </div>

        <StaggerList className="grid lg:grid-cols-2 gap-6 md:gap-8 w-full max-w-5xl items-stretch relative z-10">
          <StaggerItem className="glass p-6 sm:p-8 md:p-14 rounded-[2rem] md:rounded-[3rem] flex flex-col h-full hover:bg-white/[0.04] transition-colors border-white/[0.05]">
            <h3 className="text-2xl md:text-3xl font-black mb-2 text-white tracking-tight">Базовая лицензия</h3>
            <p className="text-slate-400 mb-8 md:mb-10 min-h-[48px] font-light text-sm md:text-base">
              Подходит для первого знакомства с платформой, футбольной аналитикой и модельным подходом к анализу матчей.
            </p>
            <div className="text-4xl sm:text-5xl md:text-6xl font-black mb-8 md:mb-10 text-white tracking-tighter">
              0 ₽<span className="text-base md:text-xl text-slate-500 font-light tracking-normal">/мес</span>
            </div>
            <div className="h-px w-full bg-white/[0.05] mb-8 md:mb-10"></div>
            <ul className="space-y-4 md:space-y-6 mb-10 md:mb-12 flex-1">
              <li className="flex items-center gap-3 md:gap-4 text-slate-300 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-emerald-500/10 p-1.5 rounded-full border border-emerald-500/20 shrink-0"><Check size={14} className="md:w-[16px] md:h-[16px] text-emerald-500" /></div> Базовые ML-прогнозы
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-300 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-emerald-500/10 p-1.5 rounded-full border border-emerald-500/20 shrink-0"><Check size={14} className="md:w-[16px] md:h-[16px] text-emerald-500" /></div> Ограниченный набор модельных сигналов
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-600 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-white/[0.02] p-1.5 rounded-full shrink-0"><X size={14} className="md:w-[16px] md:h-[16px] text-slate-600" /></div> Нет AI risk manager
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-600 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-white/[0.02] p-1.5 rounded-full shrink-0"><X size={14} className="md:w-[16px] md:h-[16px] text-slate-600" /></div> Нет backtest engine
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-600 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-white/[0.02] p-1.5 rounded-full shrink-0"><X size={14} className="md:w-[16px] md:h-[16px] text-slate-600" /></div> Нет CLV tracker
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-600 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-white/[0.02] p-1.5 rounded-full shrink-0"><X size={14} className="md:w-[16px] md:h-[16px] text-slate-600" /></div> Нет full match analytics
              </li>
              <li className="flex items-center gap-3 md:gap-4 text-slate-600 font-light text-sm sm:text-base md:text-lg">
                <div className="bg-white/[0.02] p-1.5 rounded-full shrink-0"><X size={14} className="md:w-[16px] md:h-[16px] text-slate-600" /></div> Нет upcoming match deep context
              </li>
            </ul>
            <Link href="/register" className="w-full text-center glass hover:bg-white/[0.05] text-white font-bold py-4 md:py-5 rounded-2xl transition-all duration-300 text-base md:text-lg">
              Создать аккаунт
            </Link>
          </StaggerItem>

          <StaggerItem className="group relative bg-[#0a0f1a] border border-blue-500/30 p-6 sm:p-8 md:p-14 rounded-[2rem] md:rounded-[3rem] flex flex-col h-full shadow-[0_0_50px_-12px_rgba(59,130,246,0.35)] hover:shadow-[0_0_80px_-10px_rgba(59,130,246,0.5)] lg:scale-105 hover:lg:scale-[1.07] transition-all duration-700 z-10 glow-border overflow-hidden mt-0 lg:mt-0">
            <div className="absolute inset-0 z-0 opacity-20 mix-blend-screen pointer-events-none scale-150 -translate-y-1/4 translate-x-1/4 hidden md:block">
              <QbOrbit />
            </div>
            <div className="absolute inset-0 bg-gradient-to-b from-transparent via-[#0a0f1a]/80 to-[#0a0f1a] z-0 pointer-events-none transition-opacity duration-700 group-hover:opacity-80"></div>
            <div className="absolute top-0 inset-x-0 h-px bg-gradient-to-r from-transparent via-blue-500 to-transparent opacity-50 group-hover:opacity-100 transition-opacity duration-700"></div>

            <div className="absolute top-5 right-5 md:top-6 md:right-8 bg-blue-500/10 border border-blue-500/30 text-blue-400 px-3 md:px-4 py-1 md:py-1.5 rounded-full text-[8px] md:text-[10px] font-black tracking-[0.2em] uppercase shadow-[0_0_20px_rgba(59,130,246,0.3)] z-10">
              Выбор профи
            </div>

            <h3 className="text-3xl md:text-4xl font-black mb-2 text-white tracking-tighter relative z-10 group-hover:text-blue-100 transition-colors duration-500">
              PRO Лицензия
            </h3>
            <p className="text-blue-200/70 mb-8 md:mb-10 min-h-[48px] font-light text-sm md:text-lg relative z-10">
              PRO-доступ к пяти ключевым модулям: AI risk manager, CLV tracker, backtest engine, full match analytics и upcoming match deep context.
            </p>
            <div className="text-4xl sm:text-5xl md:text-6xl font-black mb-8 md:mb-10 text-white tracking-tighter relative z-10">
              490 ₽<span className="text-base md:text-xl text-blue-400 font-light tracking-normal">/мес</span>
            </div>
            <div className="h-px w-full bg-blue-500/20 mb-8 md:mb-10 relative z-10"></div>
            <ul className="space-y-4 md:gap-6 mb-10 md:mb-12 flex-1 relative z-10">
              {[
                'AI risk manager',
                'CLV tracker',
                'Backtest engine',
                'Full match analytics',
                'Upcoming match deep context',
              ].map((text, i) => (
                <li key={i} className="flex items-center gap-3 md:gap-4 text-white font-light text-sm sm:text-base md:text-lg">
                  <div className="bg-blue-500/20 p-1.5 rounded-full border border-blue-500/30 shadow-[0_0_10px_rgba(59,130,246,0.2)] shrink-0">
                    <Check size={14} className="md:w-[16px] md:h-[16px] text-blue-400" />
                  </div>{' '}
                  {text}
                </li>
              ))}
            </ul>
            <MagneticButton className="w-full relative z-10 mt-auto">
              <Link
                href="/register"
                className="w-full text-center flex justify-center items-center gap-2 bg-blue-600 hover:bg-blue-500 text-white font-black py-4 md:py-6 rounded-2xl transition-all shadow-[0_0_40px_rgba(37,99,235,0.4)] group-hover:shadow-[0_0_60px_rgba(37,99,235,0.6)] hover:-translate-y-1 text-base md:text-lg duration-500"
              >
                Оформить подписку
              </Link>
            </MagneticButton>
          </StaggerItem>
        </StaggerList>

        <section className="w-full max-w-5xl mt-14 md:mt-20 relative z-10">
          <div className="glass rounded-[2rem] md:rounded-[3rem] p-6 md:p-10 border border-white/[0.05]">
            <h2 className="text-2xl sm:text-3xl md:text-3xl font-black text-white tracking-tight mb-4 break-words">
              Сколько стоит доступ к аналитической платформе QuantBet
            </h2>
            <div className="space-y-4 text-slate-300 font-light text-sm sm:text-base md:text-lg leading-relaxed">
              <p>
                Страница Pricing помогает быстро понять различия между базовым и PRO-доступом, стоимость подписки и набор доступных аналитических модулей.
              </p>
              <p>
                Базовый тариф подходит для первого знакомства с интерфейсом, модельными сигналами и футбольной аналитикой. PRO-тариф рассчитан на пользователей, которым нужны AI risk manager, исторические сценарии, расширенный анализ матчей и глубокий контекст событий.
              </p>
              <p>
                QuantBet позиционируется как аналитическая платформа для работы с футбольными данными, вероятностными сценариями и AI-анализом матчей в едином интерфейсе.
              </p>
            </div>
          </div>
        </section>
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
              Профессиональные предиктивные модели, AI-анализ матчей и инструменты интерпретации футбольных данных в одном рабочем интерфейсе.
            </p>
            <a
              href="mailto:support@quantbet.ru"
              className="inline-flex max-w-full items-center gap-3 px-4 py-3 md:px-6 md:py-3 rounded-xl glass text-slate-300 hover:text-white hover:border-white/[0.1] transition-all font-medium group text-sm md:text-base break-all"
            >
              <Mail size={18} className="text-blue-400 group-hover:scale-110 transition-transform shrink-0" /> support@quantbet.ru
            </a>
          </div>

          <div className="lg:col-span-2 lg:col-start-7">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Продукт</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/pricing" className="hover:text-blue-400 transition-colors">Тарифы</Link></li>
              <li><Link href="/faq" className="hover:text-blue-400 transition-colors">База знаний</Link></li>
              <li><Link href="/login" className="hover:text-blue-400 transition-colors">Вход</Link></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Поддержка</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/contact" className="hover:text-blue-400 transition-colors">Служба поддержки</Link></li>
              <li><a href="https://t.me/DmitriyKh0" target="_blank" rel="noreferrer" className="hover:text-blue-400 transition-colors">Telegram Чат</a></li>
            </ul>
          </div>

          <div className="lg:col-span-2">
            <h4 className="font-bold text-white mb-4 md:mb-8 uppercase tracking-widest text-xs md:text-sm">Legal</h4>
            <ul className="space-y-3 md:space-y-5 text-slate-400 font-medium text-sm md:text-base">
              <li><Link href="/legal/terms" className="hover:text-blue-400 transition-colors">Соглашение</Link></li>
              <li><Link href="/legal/privacy" className="hover:text-blue-400 transition-colors">Конфиденциальность</Link></li>
              <li><Link href="/legal/responsible-gambling" className="text-orange-400 hover:text-orange-300 transition-colors flex items-center gap-2"><ShieldCheck size={14} />Ответственная игра</Link></li>
            </ul>
          </div>
        </div>

        <div className="max-w-7xl mx-auto pt-6 md:pt-8 border-t border-white/[0.05] flex flex-col md:flex-row items-center justify-between gap-4 text-xs md:text-sm text-slate-500 font-medium relative z-10">
          <div className="text-center md:text-left">&copy; {new Date().getFullYear()} QuantBet. Все права защищены.</div>
          <div className="text-center md:text-right max-w-md font-light">
            Отказ от ответственности: QuantBet — это ПО для статистического анализа, а не букмекерская контора. Ставки сопряжены с риском.
          </div>
        </div>
      </footer>
    </div>
  );
}
