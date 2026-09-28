"use client";

import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { PROOF } from "@/lib/proof-stats";

const FAQ = [
  {
    q: "Вы гарантируете выигрыш?",
    a: `Нет, и никто не может. Наша модель до сих пор ТОЧНЕЕ рынка не стала: Brier ${PROOF.brierModel} против ${PROOF.brierMarket} у Pinnacle — рынок лучше на ${PROOF.gap.toFixed(4)} (${PROOF.gapRelativePct}% относительно). Мы даём вероятности и показываем свою погрешность. Решение всегда за вами.`,
  },
  {
    q: "Тогда зачем вы нужны, если рынок точнее?",
    a: `Честный вопрос. Букмекер даёт одну цифру и не объясняет её. Мы показываем вероятность, её происхождение (${PROOF.nFeatures} признаков, xG, Elo, форма), измеренную погрешность по каждой лиге и расхождение с рынком по каждому исходу. Это инструмент анализа, а не «сигналы».`,
  },
  {
    q: "Как работает модель?",
    a: `CatBoost + калибратор, бленд с Poisson-моделью счёта. Обучение на ${PROOF.nTrain} матчах, валидация ${PROOF.nFolds}-fold TimeSeriesSplit на ${PROOF.nValidated} матчах out-of-sample. Ретрейн ежедневно в ${PROOF.retrainAt}. Каждый признак проходит отдельный гейт по Brier — если не улучшает, откатываем.`,
  },
  {
    q: "Почему на сайте два разных числа калибровки?",
    a: `Потому что мы показываем два независимых замера. ${PROOF.prodEcePct}% — это ECE прод-бленда (ML + Poisson), то есть того, что вы реально видите в терминале. ${PROOF.eceAvgPct}% — ECE чистого ML на большей выборке в ${PROOF.nValidated} матчей. Бленд калиброван лучше, но проверен на меньшем числе матчей. Обе цифры честные, и мы не прячем ту, что хуже.`,
  },
  {
    q: "Что вообще такое ECE?",
    a: `Expected Calibration Error — среднее расхождение между заявленной вероятностью и реальной частотой события. Если модель сто раз сказала «40%», а событие произошло 38 раз — расхождение 2 п.п. При ECE ${PROOF.prodEcePct}% наши «40%» на практике дают примерно ${PROOF.plainLowPct}–${PROOF.plainHighPct} из ста. Это среднее по всем прогнозам, а не гарантия для каждого отдельного матча: по лигам разброс от 1.9% (Championship) до 7.1% (Primeira Liga).`,
  },
  {
    q: "Сколько стоит?",
    a: `Регистрация бесплатна, базовый доступ сразу. Полный терминал — от ${PROOF.priceFrom} ₽/мес: все матчи ${PROOF.nLeagues} лиг, расхождения с рынком, движение линии, CLV-трекинг. Карту при регистрации не спрашиваем.`,
  },
  {
    q: "Это легально?",
    a: "QuantBet — программное обеспечение для статистического анализа спортивных данных. Мы не букмекер, не принимаем ставки и не оказываем финансовых услуг. Соответствие законам вашей юрисдикции — ваша ответственность.",
  },
  {
    q: "Какие лиги покрываете?",
    a: `${PROOF.nLeagues} лиг в текущей валидации: Championship, АПЛ, Ла Лига, Серия А, Бундеслига, Лига 1, Эредивизи, Примейра Лига, Brasileirão, Лига Чемпионов, FIFA World Cup. Коэффициенты — Pinnacle.`,
  },
];

export function LandingFaq() {
  const [open, setOpen] = useState<number | null>(0);

  return (
    <div className="max-w-2xl mx-auto w-full space-y-2">
      {FAQ.map((item, i) => (
        <div key={i} className="rounded-xl border border-white/[0.06] bg-white/[0.02] overflow-hidden">
          <button onClick={() => setOpen(open === i ? null : i)}
                  aria-expanded={open === i}
                  className="w-full flex items-center justify-between px-5 py-4 text-left gap-4">
            <span className="text-sm font-bold text-white">{item.q}</span>
            <ChevronDown size={16}
              className={`text-slate-500 shrink-0 transition-transform duration-200 ${
                open === i ? "rotate-180 text-cyan-400" : ""}`} />
          </button>
          {open === i && (
            <div className="px-5 pb-4 text-sm text-slate-400 leading-relaxed font-light border-t border-white/[0.04] pt-3">
              {item.a}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}
