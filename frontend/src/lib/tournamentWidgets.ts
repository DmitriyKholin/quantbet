const API_BASE =
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.API_URL ||
  'http://127.0.0.1:8000/api/v1';

export type ChampionsLeagueStandingRow = {
  pos: number;
  team: string;
  p: number;
  w: number;
  d: number;
  l: number;
  gf: number;
  ga: number;
  gd: string;
  pts: number;
};

export type ChampionsLeaguePlayoffMatch = {
  id?: number | string;
  date: string;
  home: string;
  score: string;
  away: string;
  status?: string;
  note?: string;
  source_match_id?: number | string;
};

export type ChampionsLeaguePlayoffStage = {
  title: string;
  matches: ChampionsLeaguePlayoffMatch[];
};

export type ChampionsLeagueTableWidget = {
  key?: string;
  source?: string;
  updated_at?: string | null;
  competition?: string;
  title?: string;
  subtitle?: string;
  stage_title?: string;
  winner?: { team?: string; label?: string; title?: string; subtitle?: string } | null;
  standings_title?: string;
  matches?: ChampionsLeaguePlayoffMatch[];
  stages?: ChampionsLeaguePlayoffStage[];
  standings: ChampionsLeagueStandingRow[];
};

export type WorldCupTeamRow = {
  name: string;
  flag?: string;
  dates: string[];
  played?: number;
  wins?: number;
  draws?: number;
  losses?: number;
  goals?: string;
  points?: number;
  points_pct?: string;
};

export type WorldCupGroup = {
  name: string;
  teams: WorldCupTeamRow[];
};

export type WorldCupGroupsWidget = {
  key?: string;
  source?: string;
  updated_at?: string | null;
  title?: string;
  subtitle?: string;
  groups: WorldCupGroup[];
};

export type WorldCupPlayoffMatch = {
  id?: number | string;
  date?: string;
  home?: string;
  away?: string;
  score?: string;
  status?: 'scheduled' | 'live' | 'finished' | string;
  winner?: string | null;
  note?: string;
  source_match_id?: number | string;
};

export type WorldCupPlayoffStage = {
  title: string;
  matches: WorldCupPlayoffMatch[];
};

export type WorldCupPlayoffWidget = {
  key?: string;
  source?: string;
  updated_at?: string | null;
  competition?: string;
  title?: string;
  subtitle?: string;
  stages: WorldCupPlayoffStage[];
  source_match_count?: number;
  playoff_start?: string;
};

async function fetchJson<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(`${API_BASE}${path}`, {
      cache: 'no-store',
      headers: {
        Accept: 'application/json',
      },
    });

    if (!response.ok) {
      return null;
    }

    return (await response.json()) as T;
  } catch {
    return null;
  }
}

export async function getChampionsLeagueTableWidget(): Promise<ChampionsLeagueTableWidget | null> {
  const data = await fetchJson<ChampionsLeagueTableWidget>('/seo/champions-league/table');

  if (!data || !Array.isArray(data.standings)) {
    return null;
  }

  if (!Array.isArray(data.matches) && !Array.isArray(data.stages)) {
    return null;
  }

  return data;
}

export async function getWorldCupGroupsWidget(): Promise<WorldCupGroupsWidget | null> {
  const data = await fetchJson<WorldCupGroupsWidget>('/seo/world-cup-2026/groups');

  if (!data || !Array.isArray(data.groups)) {
    return null;
  }

  return data;
}

export async function getWorldCupPlayoffWidget(): Promise<WorldCupPlayoffWidget | null> {
  const data = await fetchJson<WorldCupPlayoffWidget>('/seo/world-cup-2026/playoff');

  if (!data || !Array.isArray(data.stages)) {
    return null;
  }

  return data;
}
