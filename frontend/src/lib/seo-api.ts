const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.API_URL ||
  'http://api:8000/api/v1';

export type SeoMatchPage = {
  match_id?: number;
  slug: string;
  match_name: string;
  home_team: string;
  away_team: string;
  league_name?: string;
  league_code?: string;
  league_slug?: string;
  match_date?: string;
  probabilities: {
    home?: number;
    draw?: number;
    away?: number;
  };
  fair_odds: {
    home?: number;
    draw?: number;
    away?: number;
  };
  market_odds: {
    home?: number;
    draw?: number;
    away?: number;
  };
  value_flags: Record<string, {
    label: string;
    has_value: boolean;
    edge_pct?: number;
  }>;
  best_value?: {
    outcome: string;
    label: string;
    has_value: boolean;
    edge_pct?: number;
  };
  xg?: {
    home: number;
    away: number;
    total: number;
  };
  form?: {
    home_strength: number;
    away_strength: number;
  };
  line_movement?: {
    created_at?: string;
    bookmaker?: string;
    home?: number;
    draw?: number;
    away?: number;
    is_closing?: boolean;
  }[];
  top_scores?: {
    score: string;
    prob: number;
  }[];
  model_history?: {
    source_note?: string;
    blend_weights?: Record<string, number>;
    market_vs_model_divergence?: Record<string, number>;
  };
  plain_explanation?: string;
  related_breakdowns?: {
    slug: string;
    title: string;
    created_at: string;
  }[];
};

export type SeoIndexUrl = {
  slug?: string;
  url: string;
  title?: string;
  name?: string;
  league_name?: string;
  league_code?: string;
  code?: string;
  match_date?: string;
  seo_score?: number;
  indexable?: boolean;
  analysis_level?: 'basic' | 'full' | 'top' | 'hub' | 'world_cup' | string;
  priority?: number;
  changefreq?: 'always' | 'hourly' | 'daily' | 'weekly' | 'monthly' | 'yearly' | 'never' | string;
  is_world_cup?: boolean;
  is_champions_league?: boolean;
};

export type SeoIndex = {
  generated_at: string;
  matches: SeoIndexUrl[];
  teams: SeoIndexUrl[];
  leagues: SeoIndexUrl[];
  world_cup?: {
    pages?: SeoIndexUrl[];
    teams?: SeoIndexUrl[];
    matches?: SeoIndexUrl[];
  };
  champions_league?: {
    pages?: SeoIndexUrl[];
    teams?: SeoIndexUrl[];
    matches?: SeoIndexUrl[];
  };
};

export type TeamSeoPage = {
  team_slug: string;
  team_name: string;
  title: string;
  description: string;
  matches: SeoMatchPage[];
  summary: {
    matches_count: number;
    value_candidates: number;
  };
  related_breakdowns?: {
    slug: string;
    title: string;
    created_at: string;
  }[];
};

export type LeagueSeoPage = {
  league_slug: string;
  league_code?: string;
  league_name: string;
  title: string;
  description: string;
  matches: SeoMatchPage[];
  summary: {
    matches_count: number;
    value_candidates: number;
  };
};

async function seoFetch<T>(path: string): Promise<T | null> {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      next: { revalidate: 1800 },
    });

    if (!res.ok) {
      return null;
    }

    return (await res.json()) as T;
  } catch {
    return null;
  }
}

export function getSeoIndex() {
  return seoFetch<SeoIndex>('/seo/programmatic-index');
}

export function getSeoMatch(slug: string) {
  return seoFetch<SeoMatchPage>(`/seo/match/${encodeURIComponent(slug)}`);
}

export function getTeamSeoPage(teamSlug: string) {
  return seoFetch<TeamSeoPage>(`/seo/team/${encodeURIComponent(teamSlug)}/value-bets`);
}

export function getLeagueSeoPage(leagueSlug: string) {
  return seoFetch<LeagueSeoPage>(`/seo/league/${encodeURIComponent(leagueSlug)}/odds-movement`);
}

export function formatPct(value?: number | null) {
  if (value === undefined || value === null || Number.isNaN(value)) return '—';
  return `${Number(value).toFixed(2)}%`;
}

export function formatOdd(value?: number | null) {
  if (value === undefined || value === null || Number.isNaN(value)) return '—';
  return Number(value).toFixed(2);
}

export function formatDate(value?: string | null) {
  if (!value) return 'Дата уточняется';
  try {
    return new Intl.DateTimeFormat('ru-RU', {
      day: '2-digit',
      month: 'long',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(value));
  } catch {
    return value;
  }
}

export function outcomeName(key: string) {
  if (key === 'home') return 'П1';
  if (key === 'draw') return 'X';
  if (key === 'away') return 'П2';
  return key;
}