import React from 'react';
import Link from 'next/link';
import {
  Lock,
  ArrowRight,
  ShieldCheck,
  BrainCircuit,
  Target,
  TrendingUp,
  LineChart,
  CalendarClock,
} from 'lucide-react';

interface PaywallCardProps {
  variant?: 'inline' | 'overlay';
  title?: string;
  description?: string;
  priceRub?: number;
}

const PRO_FEATURES = [
  {
    icon: <BrainCircuit size={16} />,
    title: 'AI risk manager',
    description: 'Контекст матча, травмы, хаос, confidence и lineup risk.',
  },
  {
    icon: <Target size={16} />,
    title: 'CLV tracker',
    description: 'Контроль качества входа против closing line и системный аудит перевеса.',
  },
  {
    icon: <TrendingUp size={16} />,
    title: 'Backtest engine',
    description: 'Историческая симуляция стратегии, ROI, drawdown и equity curve.',
  },
  {
    icon: <LineChart size={16} />,
    title: 'Full match analytics',
    description: 'Полная матч-аналитика: вероятности, divergence, edge и score matrix.',
  },
  {
    icon: <CalendarClock size={16} />,
    title: 'Upcoming match deep context',
    description: 'Глубокий контекст будущих матчей с AI summary и предматч-разбором.',
  },
];

export function PaywallCard({
  variant = 'inline',
  title = 'Доступно обновление',
  description = 'Разблокируйте PRO: AI risk manager, CLV tracker, backtest engine, full match analytics и upcoming match deep context.',
  priceRub = 490,
}: PaywallCardProps) {
  if (variant === 'overlay') {
    return (
      <div className="absolute inset-0 z-20 flex flex-col rounded-[1.5rem] md:rounded-[2rem] overflow-hidden">
        <div className="absolute inset-0 bg-[#030712]/80 backdrop-blur-md"></div>
        <div className="relative z-10 flex-1 overflow-y-auto p-4 md:p-8 flex flex-col items-center justify-center">
          <div className="glass border-blue-500/30 p-6 md:p-12 rounded-[2rem] md:rounded-[3rem] max-w-4xl w-full text-center premium-shadow relative overflow-hidden glow-border my-auto shrink-0">
            <div className="absolute -top-20 -left-20 text-blue-500/10 pointer-events-none">
              <Lock size={300} />
            </div>

            <div className="bg-blue-500/20 w-16 h-16 md:w-24 md:h-24 rounded-full flex items-center justify-center mx-auto mb-6 md:mb-8 border border-blue-500/30 relative z-10 shadow-[0_0_30px_rgba(59,130,246,0.3)]">
              <Lock className="text-blue-400" size={28} />
            </div>

            <h2 className="text-2xl sm:text-3xl md:text-4xl font-black text-white mb-4 relative z-10 tracking-tighter break-words">
              {title}
            </h2>

            <p className="text-slate-300 mb-8 text-sm sm:text-base md:text-xl leading-relaxed font-light relative z-10 max-w-3xl mx-auto">
              {description}
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 md:gap-4 text-left mb-8 md:mb-10 relative z-10">
              {PRO_FEATURES.map((feature) => (
                <div
                  key={feature.title}
                  className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4 md:p-5"
                >
                  <div className="flex items-center gap-2 text-blue-400 mb-2">
                    {feature.icon}
                    <span className="text-sm md:text-base font-black text-white tracking-tight break-words">
                      {feature.title}
                    </span>
                  </div>
                  <p className="text-sm text-slate-400 font-light leading-relaxed">
                    {feature.description}
                  </p>
                </div>
              ))}
            </div>

            <div className="text-3xl sm:text-4xl md:text-5xl font-black text-white mb-8 md:mb-10 relative z-10 tracking-tighter">
              {priceRub} ₽
              <span className="text-lg md:text-2xl text-slate-500 font-normal tracking-normal">/мес</span>
            </div>

            <Link
              href="/dashboard/subscription"
              className="bg-white hover:bg-slate-200 text-slate-950 font-black py-4 md:py-5 px-6 md:px-10 rounded-2xl transition-all inline-flex items-center justify-center gap-3 w-full text-base md:text-xl shadow-[0_0_30px_rgba(255,255,255,0.2)] hover:scale-[1.02] duration-300 relative z-10"
            >
              <ShieldCheck size={22} /> Разблокировать доступ
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="relative bg-gradient-to-r from-blue-900/40 via-indigo-900/20 to-[#030712] border border-blue-500/30 p-6 md:p-8 lg:p-10 rounded-[2rem] premium-shadow overflow-hidden group">
      <div className="absolute -right-20 -top-20 opacity-10 group-hover:opacity-20 transition-opacity duration-700 pointer-events-none text-blue-400">
        <Lock size={300} />
      </div>

      <div className="relative z-10 flex flex-col gap-8">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 text-blue-400 text-xs font-black uppercase tracking-widest mb-4">
              <Lock size={14} /> Только для PRO
            </div>
            <h3 className="text-2xl md:text-3xl font-black text-white mb-3 tracking-tight break-words">{title}</h3>
            <p className="text-slate-300 text-base md:text-lg font-light leading-relaxed">{description}</p>
          </div>

          <div className="relative z-10 shrink-0 w-full lg:w-auto">
            <Link
              href="/dashboard/subscription"
              className="w-full bg-white hover:bg-slate-200 text-slate-950 font-black py-4 px-6 md:px-10 rounded-2xl transition-all shadow-[0_0_30px_rgba(255,255,255,0.2)] flex items-center justify-center gap-3 text-base md:text-lg hover:scale-105 duration-300"
            >
              Перейти за {priceRub} ₽ <ArrowRight size={20} />
            </Link>
          </div>
        </div>

        <div className="rounded-[1.5rem] border border-white/[0.08] bg-black/20 p-5 md:p-6">
          <div className="flex items-center gap-2 mb-4">
            <ShieldCheck size={16} className="text-blue-400" />
            <h4 className="text-sm md:text-base font-black text-white uppercase tracking-widest">
              Pro feature matrix
            </h4>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-5 gap-3 md:gap-4">
            {PRO_FEATURES.map((feature) => (
              <div
                key={feature.title}
                className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4"
              >
                <div className="flex items-center gap-2 text-blue-400 mb-2">
                  {feature.icon}
                  <span className="text-sm font-black text-white tracking-tight break-words">
                    {feature.title}
                  </span>
                </div>
                <p className="text-xs md:text-sm text-slate-400 font-light leading-relaxed">
                  {feature.description}
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}