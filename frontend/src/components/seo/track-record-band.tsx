'use client';

import { useEffect, useState } from 'react';
import { Activity, TrendingUp, Wallet, CheckCircle2 } from 'lucide-react';

type TrackRecord = {
  generated: number;
  placed: number;
  settled: number;
  pnl: number;
  roi_pct: number;
  win_rate_pct: number;
  avg_clv_pct: number;
  clv_sample: number;
};

export function TrackRecordBand() {
  const [data, setData] = useState<TrackRecord | null>(null);

  useEffect(() => {
    let alive = true;
    const base = process.env.NEXT_PUBLIC_API_URL;
    if (!base) return;

    fetch(`${base}/performance/public-track-record`, { cache: 'no-store' })
      .then((r) => (r.ok ? r.json() : null))
      .then((json) => {
        if (alive && json && typeof json.settled === 'number') {
          setData(json);
        }
      })
      .catch(() => {
        /* тихо игнорируем — блок просто не покажется */
      });

    return () => {
      alive = false;
    };
  }, []);

  // Главную не ломаем: нет данных или пустая выборка — блок скрыт.
  if (!data || !data.settled || data.settled < 1) return null;

  const roiPositive = data.roi_pct >= 0;
  const pnlFormatted = new Intl.NumberFormat('ru-RU').format(Math.round(data.pnl));
  const roiFormatted = `${roiPositive ? '+' : ''}${data.roi_pct.toFixed(1)}%`;

  const stats = [
    {
      icon: Activity,
      value: new Intl.NumberFormat('ru-RU').format(data.generated),
      label: 'Сигналов сгенерировано ИИ',
    },
    {
      icon: TrendingUp,
      value: roiFormatted,
      label: 'ROI виртуального банка',
      accent: roiPositive,
    },
    {
      icon: Wallet,
      value: `${roiPositive ? '+' : ''}${pnlFormatted} ₽`,
      label: 'Бумажная прибыль',
      accent: roiPositive,
    },
    {
      icon: CheckCircle2,
      value: new Intl.NumberFormat('ru-RU').format(data.settled),
      label: 'Рассчитанных сигналов',
    },
  ];

  return (
    <section className="max-w-7xl mx-auto w-full px-4 md:px-6 py-8 md:py-12 relative z-20">
      <div className="glass rounded-[2rem] md:rounded-[3rem] p-6 md:p-12 border border-white/[0.05]">
        <div className="flex flex-col md:flex-row md:items-end md:justify-between gap-4 mb-8">
          <div>
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/20 mb-4">
              <span className="w-2 h-2 rounded-full bg-blue-400 animate-pulse"></span>
              <span className="text-blue-400 font-bold text-xs uppercase tracking-wider">
                Live трек-рекорд
              </span>
            </div>
            <h2 className="text-2xl sm:text-3xl md:text-5xl font-black text-white tracking-tighter break-words">
              Как работает модель на дистанции
            </h2>
          </div>
          <p className="text-slate-400 text-sm font-light max-w-sm">
            Каждый сигнал ИИ отслеживается с фиксированной виртуальной ставкой —
            как если бы вы следовали всем рекомендациям на «бумажном» банке.
            Реальные деньги не используются. Цифры обновляются автоматически.
          </p>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 md:gap-6">
          {stats.map((s, i) => {
            const Icon = s.icon;
            return (
              <div
                key={i}
                className="rounded-2xl bg-white/[0.02] border border-white/[0.05] p-5 md:p-6"
              >
                <Icon
                  className={`w-6 h-6 mb-3 ${
                    s.accent ? 'text-emerald-400' : 'text-blue-400'
                  }`}
                />
                <div
                  className={`text-2xl md:text-4xl font-black tracking-tighter mb-1 ${
                    s.accent ? 'text-emerald-400' : 'text-white'
                  }`}
                >
                  {s.value}
                </div>
                <div className="text-slate-400 text-xs md:text-sm font-light leading-snug">
                  {s.label}
                </div>
              </div>
            );
          })}
        </div>

        <p className="mt-6 text-slate-500 text-xs font-light leading-relaxed">
          Прибыль рассчитана на виртуальном банке по истории сигналов и не является
          реальным доходом или гарантией результата. Прошлые показатели не
          гарантируют будущих. Ставки связаны с риском — играйте ответственно.
        </p>
      </div>
    </section>
  );
}
