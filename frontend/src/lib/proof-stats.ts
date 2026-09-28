/**
 * ЕДИНЫЙ ИСТОЧНИК ПРАВДЫ по метрикам модели для публичных страниц.
 *
 * ⚠️ ОБНОВЛЯТЬ ТОЛЬКО ПО ВЫВОДУ:
 *   docker compose exec -T api python -m src.analysis.model_validation
 *   docker compose exec -T api python -m src.scripts.tune_blend_weights_honest
 *
 * Последний прогон: 2026-08-31 20:22 UTC
 *
 * ДВА КОНТУРА ИЗМЕРЕНИЯ — не путать:
 *   prod*  — ML+Poisson бленд (то, что реально получает пользователь),
 *            holdout фолд 5, 492 матча. Источник: tune_blend_weights_honest.
 *   gate*  — чистый ML, 2460 матчей out-of-sample. Источник: model_validation.
 *
 * НЕ брать ece_avg из backend/models/reports/latest.json — там другой метод
 * усреднения, даёт заниженное 0.013 против реальных 0.026.
 */

export const PROOF = {
  gateRunAt: '31 августа 2026',
  retrainAt: '04:40 UTC',

  // ── ПРОД-БЛЕНД: главные цифры лендинга (что получает пользователь) ──
  prodBrier: 0.2061,
  prodMarket: 0.1965,
  prodGap: 0.0096,
  prodGapRelPct: 4.9,
  prodEcePct: 1.7,
  prodNMatches: 492,

  // ── ГЕЙТ (чистый ML): второй независимый замер ──
  brierModel: 0.2089,
  brierMarket: 0.1998,
  gap: 0.0091,
  gapRelativePct: 4.6,
  eceAvg: 0.0263,
  eceAvgPct: 2.6,
  eceP1: 0.0334,
  eceX: 0.0153,
  eceP2: 0.0301,

  // ── Выборка ──
  nTrain: 2956,
  nValidated: 2460,
  nFeatures: 26,
  nLeagues: 11,
  nFolds: 5,

  // ── Важность признаков (из ФАЗА 2 диагностики) ──
  eloImportancePct: 17.1,
  xgImportancePct: 15.0,

  // Человеческая расшифровка ECE для лендинга: 40% ± 1.7 п.п.
  plainAnchorPct: 40,
  plainLowPct: 38,
  plainHighPct: 42,

  priceFrom: 490,
} as const;

/** Сравнение двух контуров — рендерится таблицей в блоке доказательств. */
export const MEASUREMENTS = [
  {
    key: 'prod',
    label: 'Прод-бленд',
    sublabel: 'ML + Poisson — что видит пользователь',
    brier: PROOF.prodBrier,
    market: PROOF.prodMarket,
    gap: PROOF.prodGap,
    ecePct: PROOF.prodEcePct,
    n: PROOF.prodNMatches,
    primary: true,
  },
  {
    key: 'gate',
    label: 'Чистый ML',
    sublabel: 'Гейт модели — большая выборка',
    brier: PROOF.brierModel,
    market: PROOF.brierMarket,
    gap: PROOF.gap,
    ecePct: PROOF.eceAvgPct,
    n: PROOF.nValidated,
    primary: false,
  },
] as const;

/** ECE по лигам — из гейта. Сумма матчей = 2460. */
export const LEAGUE_ECE = [
  { name: 'Championship',     ecePct: 1.93, matches: 383 },
  { name: 'La Liga',          ecePct: 3.70, matches: 276 },
  { name: 'Ligue 1',          ecePct: 4.39, matches: 207 },
  { name: 'Serie A',          ecePct: 4.78, matches: 283 },
  { name: 'Brasileirão',      ecePct: 5.48, matches: 160 },
  { name: 'Eredivisie',       ecePct: 5.50, matches: 220 },
  { name: 'FIFA World Cup',   ecePct: 5.56, matches: 79  },
  { name: 'Bundesliga',       ecePct: 5.66, matches: 215 },
  { name: 'Premier League',   ecePct: 6.47, matches: 275 },
  { name: 'Champions League', ecePct: 6.97, matches: 134 },
  { name: 'Primeira Liga',    ecePct: 7.13, matches: 228 },
] as const;

/**
 * Демо-матч. ТОЛЬКО поля из backend/models/latest_predictions.json (id 3615).
 */
export const DEMO_MATCH = {
  matchId: 3615,
  home: 'Бразилия',
  away: 'Япония',
  league: 'FIFA World Cup',
  date: '29 июня 2026',
  prob1: 43.7,
  probX: 27.7,
  prob2: 28.5,
  homeXg: 1.2,
  awayXg: 0.9,
  bttsYes: 43.3,
  over25: 34.9,
  odds: { home: 1.78, draw: 3.71, away: 5.24 },
  bookmaker: 'Pinnacle',
  implied1: 55.0,
  impliedX: 26.4,
  implied2: 18.7,
  blend: { ml: 0.8, poisson: 0.2 },
} as const;

export const DEMO_EDGE = {
  outcome: 'П2',
  model: DEMO_MATCH.prob2,
  market: DEMO_MATCH.implied2,
  deltaPp: +9.8,
} as const;
