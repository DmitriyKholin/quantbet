export type PublicPreviewMatch = {
  key: string;
  title: string;
  matchName: string;
  league: string;
  kickoff: string | null;
  href: string;
  source: 'value' | 'analytics' | 'public';
  signal: string;
  analysis: string;
  probabilityPreview?: string;
  confidenceLabel?: string;
  riskLabel?: string;
  marketContext?: string;
  modelFactors?: string[];
  terminalUnlock?: string;
};

function getApiBase(): string {
  const raw =
    process.env.INTERNAL_API_URL ||
    process.env.NEXT_PUBLIC_API_URL ||
    process.env.API_URL ||
    'http://api:8000/api/v1';

  return raw.replace(/\/$/, '');
}

async function fetchJson(path: string): Promise<unknown> {
  const url = `${getApiBase()}${path.startsWith('/') ? path : `/${path}`}`;

  try {
    const response = await fetch(url, {
      cache: 'no-store',
      headers: {
        Accept: 'application/json',
      },
    });

    if (!response.ok) {
      return null;
    }

    return await response.json();
  } catch {
    return null;
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function getStringArray(obj: Record<string, unknown>, keys: string[]): string[] {
  for (const key of keys) {
    const value = obj[key];

    if (Array.isArray(value)) {
      return value
        .filter((item): item is string => typeof item === 'string' && item.trim().length > 0)
        .map((item) => item.trim());
    }
  }

  return [];
}

function getString(obj: Record<string, unknown>, keys: string[]): string {
  for (const key of keys) {
    const value = obj[key];

    if (typeof value === 'string' && value.trim()) {
      return value.trim();
    }

    if (typeof value === 'number' && Number.isFinite(value)) {
      return String(value);
    }
  }

  return '';
}

function collectObjects(data: unknown): Record<string, unknown>[] {
  if (!data) return [];

  if (Array.isArray(data)) {
    return data.filter(isRecord);
  }

  if (!isRecord(data)) {
    return [];
  }

  const directArrays = ['items', 'results', 'matches', 'data', 'value_bets', 'upcoming'];

  for (const key of directArrays) {
    const value = data[key];
    if (Array.isArray(value)) {
      return value.filter(isRecord);
    }
  }

  return [];
}

function normalizeMatch(
  obj: Record<string, unknown>,
  source: 'value' | 'analytics' | 'public',
): PublicPreviewMatch | null {
  const title =
    getString(obj, ['title', 'match_name', 'match', 'fixture']) ||
    [getString(obj, ['home_team', 'home']), getString(obj, ['away_team', 'away'])]
      .filter(Boolean)
      .join(' — ');

  if (!title) return null;

  const league = getString(obj, ['league', 'competition', 'tournament']) || 'Football';
  const kickoff = getString(obj, ['kickoff', 'date', 'match_date', 'start_time']) || null;

  const directSignal = getString(obj, ['signal', 'public_signal']);
  const signal =
    directSignal ||
    (source === 'value'
      ? 'Value preview: модель видит потенциальное расхождение с рынком'
      : 'Model preview: матч подходит для предварительного разбора');

  const directAnalysis = getString(obj, ['analysis', 'public_analysis', 'preview']);
  const analysis =
    directAnalysis ||
    `${title}: публичный preview QuantBet показывает общий аналитический сценарий без раскрытия платных value-метрик. Полная аналитика, fair odds, вероятности и движение линии доступны в терминале.`;

  const probabilityPreview =
    getString(obj, [
      'probabilityPreview',
      'probability_preview',
      'public_probability',
      'model_probability',
      'probability',
      'p_model',
    ]) ||
    'Вероятностный контур: модель оценивает матч по форме команд, силе атаки/обороны и рыночному ожиданию без раскрытия точных платных value-метрик.';

  const confidenceLabel =
    getString(obj, [
      'confidenceLabel',
      'confidence_label',
      'confidence',
      'model_confidence',
      'public_confidence',
    ]) || 'Публичная уверенность: средняя';

  const riskLabel =
    getString(obj, ['riskLabel', 'risk_label', 'risk', 'variance_label', 'volatility']) ||
    'Риск: умеренный';

  const marketContext =
    getString(obj, [
      'marketContext',
      'market_context',
      'odds_context',
      'market_note',
      'line_movement',
      'market_summary',
    ]) ||
    'Рынок проверяется на отклонение между текущей линией букмекеров и внутренней оценкой QuantBet. Точные fair odds доступны в терминале.';

  const modelFactors = getStringArray(obj, [
    'modelFactors',
    'model_factors',
    'factors',
    'key_factors',
    'drivers',
  ]);

  const terminalUnlock =
    getString(obj, [
      'terminalUnlock',
      'terminal_unlock',
      'unlock_text',
      'paid_unlock',
      'terminal_note',
    ]) ||
    'В терминале открываются fair odds, вероятность по рынкам, value-разница, движение линии и полный разбор модели.';

  const href = getString(obj, ['href', 'url', 'link']) || '/pricing';
  const key = getString(obj, ['key', 'id', 'match_id']) || `${source}:${title}`;

  return {
    key,
    title,
    matchName: title,
    league,
    kickoff,
    href,
    source,
    signal,
    analysis,
    probabilityPreview,
    confidenceLabel,
    riskLabel,
    marketContext,
    modelFactors:
      modelFactors.length > 0
        ? modelFactors
        : [
            'Текущая форма и результативность команд',
            'Домашний/выездной профиль и календарная нагрузка',
            'Сравнение рыночной линии с внутренней оценкой модели',
          ],
    terminalUnlock,
  };
}

export async function getPublicPreviewMatches(options?: {
  limit?: number;
  league?: 'champions-league';
}): Promise<PublicPreviewMatch[]> {
  const limit = options?.limit || 6;
  const publicPreviewPath = `/seo/public-preview?limit=${limit}${
    options?.league ? `&league=${options.league}` : ''
  }`;

  const publicData = await fetchJson(publicPreviewPath);
  const rawPublic = collectObjects(publicData);

  const normalized = rawPublic
    .map((item) => normalizeMatch(item, 'public'))
    .filter(Boolean) as PublicPreviewMatch[];

  const unique = new Map<string, PublicPreviewMatch>();

  for (const item of normalized) {
    const identity = item.title.toLowerCase();
    if (!unique.has(identity)) {
      unique.set(identity, item);
    }
  }

  return Array.from(unique.values()).slice(0, limit);
}
