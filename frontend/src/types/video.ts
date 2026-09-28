// Типы видео-фабрики. Соответствуют src/schemas/video_schemas.py (Фаза 11).
// format = ТЕМАТИКА ролика (top3/facts/news_take/...), не соотношение сторон:
// вертикаль 9:16 — константа проекта и в интерфейсе не выбирается.

export type Platform = 'instagram' | 'youtube';

export interface FormatOption {
  key: string;
  title: string;
  description: string;
  uses_db_numbers: boolean;
  target_duration_sec: number;
}

export interface StyleOption {
  key: string;
  title: string;
  bg: string;
  primary: string;
  accent: string;
}

export interface VideoCatalog {
  formats: FormatOption[];
  styles: StyleOption[];
}

// Статус публикации по платформам: { instagram: 'done', youtube: 'pending' }
export type PublishState = Partial<Record<Platform, string>>;

export interface VideoRenderJobListItem {
  id: number;
  status: string;
  progress: number;
  format: string;
  format_title?: string | null;
  style?: string | null;
  style_title?: string | null;
  topic?: string | null;
  review_status: string;
  error_message?: string | null;
  source_ref?: string | null;
  created_at: string;
  thumbnail_url?: string | null;
  publish_state: PublishState;
}

export interface VideoRenderJob extends VideoRenderJobListItem {
  voice?: string | null;
  music_on: boolean;
  match_id?: number | null;
  generated_script_id?: number | null;
  output_path?: string | null;
  media_url?: string | null;
  duration_sec?: number | null;
  reviewed_at?: string | null;
  auto_approve: boolean;
  target_platforms?: Platform[] | null;
  publish_at?: string | null;
  updated_at: string;
}

export interface VideoRenderJobList {
  items: VideoRenderJobListItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface VideoPublishJob {
  id: number;
  video_render_job_id: number;
  platform: Platform;
  status: string;
  dry_run: boolean;
  attempts: number;
  title?: string | null;
  caption?: string | null;
  media_url?: string | null;
  external_id?: string | null;
  external_url?: string | null;
  error_message?: string | null;
  scheduled_at?: string | null;
  published_at?: string | null;
  created_at: string;
  updated_at: string;
}

export interface AutopilotSlot {
  id: number;
  enabled: boolean;
  slot_time: string;      // 'HH:MM' в таймзоне tz
  tz: string;             // 'Europe/Moscow'
  platforms: Platform[];
  lead_time_min: number;  // за сколько минут до слота стартует рендер
  last_launched_date?: string | null;
}

export interface AutopilotState {
  enabled: boolean;
  dry_run: boolean;       // true = публикации имитируются, посты не уходят
  slots: AutopilotSlot[];
}

export interface AutopilotTodayJob {
  id: number;
  slot: string;
  format: string;
  format_title?: string | null;
  style?: string | null;
  style_title?: string | null;
  status: string;
  progress: number;
  topic?: string | null;
  error_message?: string | null;
  publish_at?: string | null;
  publish_state: PublishState;
  created_at: string;
}

export interface AutopilotToday {
  slots: AutopilotSlot[];
  jobs: AutopilotTodayJob[];
}

// Системный алерт админки. Соответствует db.models.SystemAlert.
// Живёт здесь, потому что вся видео-фабрика — основной поставщик алертов
// (провал публикации, квота платформы, протухший токен).
export interface SystemAlert {
  id: number;
  severity: string;               // info | warning | critical
  category: string;               // publish_fail | quota_hit | token_* | render_fail
  title: string;
  message?: string | null;
  dedup_key?: string | null;
  meta?: Record<string, any> | null;
  metadata?: Record<string, any> | null;
  is_resolved?: boolean;
  related_job_id?: number | null;
  related_publish_id?: number | null;
  created_at: string;
  updated_at?: string;
  resolved_at?: string | null;
  acknowledged_at?: string | null;
}

// =====================================================================
// Клипы-хайлайты (Фаза Clips)
// =====================================================================
export type ClipMode = 'recent' | 'historical';

export interface ClipsJob {
  id: number;
  mode: ClipMode;
  match_id?: number | null;
  home_team?: string | null;
  away_team?: string | null;
  league_code?: string | null;
  league_name?: string | null;
  match_date?: string | null;
  home_score?: number | null;
  away_score?: number | null;
  status: string;
  step?: string | null;
  progress: number;
  error_message?: string | null;
  source_title?: string | null;
  source_url?: string | null;
  source_official: boolean;
  media_url?: string | null;
  thumbnail_url?: string | null;
  duration_sec?: number | null;
  render_job_id?: number | null;
  auto_approve: boolean;
  target_platforms?: Platform[] | null;
  created_at: string;
  updated_at: string;
}

export interface ClipsJobList {
  items: ClipsJob[];
  total: number;
  limit: number;
  offset: number;
}

export interface ClipMatchOption {
  match_id: number;
  home_team: string;
  away_team: string;
  match_date: string;
  league_code?: string | null;
  league_name?: string | null;
  home_score?: number | null;
  away_score?: number | null;
}
