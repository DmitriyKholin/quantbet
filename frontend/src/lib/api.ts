const API_URL = process.env.NEXT_PUBLIC_API_URL;
const IS_PRODUCTION = process.env.NODE_ENV === 'production';

function getToken() {
  if (typeof window === 'undefined') {
    return null;
  }

  const sessionToken = window.sessionStorage.getItem('access_token');
  if (sessionToken) {
    return sessionToken;
  }

  return window.localStorage.getItem('access_token');
}

function setAuthStorage(token: string, rememberMe: boolean) {
  if (typeof window === 'undefined') {
    return;
  }

  const targetStorage = rememberMe ? window.localStorage : window.sessionStorage;
  const otherStorage = rememberMe ? window.sessionStorage : window.localStorage;

  otherStorage.removeItem('access_token');
  targetStorage.setItem('access_token', token);
}

function clearAuthStorage() {
  if (typeof window === 'undefined') {
    return;
  }

  window.localStorage.removeItem('access_token');
  window.sessionStorage.removeItem('access_token');
}

async function fetchWithTimeout(
  input: RequestInfo | URL,
  init: RequestInit = {},
  timeoutMs = 15000
) {
  const controller = new AbortController();
  const timeout = setTimeout(() => {
    controller.abort();
  }, timeoutMs);

  try {
    const response = await fetch(input, {
      ...init,
      signal: controller.signal,
    });
    return response;
  } finally {
    clearTimeout(timeout);
  }
}

function normalizeHeaders(headers?: HeadersInit): Record<string, string> {
  if (!headers) {
    return {};
  }

  if (headers instanceof Headers) {
    return Object.fromEntries(headers.entries());
  }

  if (Array.isArray(headers)) {
    return Object.fromEntries(headers);
  }

  return { ...headers };
}

async function fetchApi(endpoint: string, options: RequestInit = {}) {
  const token = getToken();
  const headers: Record<string, string> = normalizeHeaders(options.headers);

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  if (!(options.body instanceof URLSearchParams) && options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }

  const finalUrl = `${API_URL}${endpoint}`;

  console.log('[API] request:start', {
    endpoint,
    url: finalUrl,
    method: options.method || 'GET',
    hasToken: !!token,
    isProduction: IS_PRODUCTION,
    credentials: 'include',
    bodyType:
      options.body instanceof URLSearchParams
        ? 'URLSearchParams'
        : options.body === undefined
          ? 'empty'
          : 'json-or-other',
  });

  let response: Response;

  try {
    response = await fetchWithTimeout(
      finalUrl,
      {
        ...options,
        headers,
        credentials: 'include',
      },
      15000
    );
  } catch (error: unknown) {
    const err = error as { name?: string; message?: string };

    console.error('[API] request:network_error', {
      endpoint,
      url: finalUrl,
      errorName: err?.name,
      errorMessage: err?.message,
    });

    if (err?.name === 'AbortError') {
      throw new Error(`Таймаут запроса к API: ${endpoint}`);
    }

    throw new Error(`Сетевая ошибка API: ${err?.message || 'unknown error'}`);
  }

  console.log('[API] request:response', {
    endpoint,
    url: finalUrl,
    status: response.status,
    ok: response.ok,
    redirected: response.redirected,
    type: response.type,
  });

  const raw = await response.text();
  let data: any = null;

  try {
    if (raw && raw.trim().length > 0) {
      data = JSON.parse(raw);
    }
  } catch {
    data = null;
  }

  console.log('[API] request:body', {
    endpoint,
    status: response.status,
    raw,
    parsed: data,
  });

  if (response.status === 401) {
    const isExplicitLoginRequest = endpoint === '/auth/login';
    const isAuthBootstrapRequest =
      endpoint === '/auth/me' || endpoint === '/subscription/me';

    if (!isExplicitLoginRequest && !isAuthBootstrapRequest) {
      if (typeof window !== 'undefined') {
        clearAuthStorage();
        window.location.href = '/login';
      }
    }

    throw new Error(data?.detail || data?.message || raw || 'Не авторизован');
  }

  if (!response.ok) {
    throw new Error(data?.detail || data?.message || raw || `Ошибка API (${response.status})`);
  }

  return data !== null ? data : raw || null;
}

export const api = {
  login: (email: string, password: string, rememberMe: boolean = false) => {
    const params = new URLSearchParams();
    params.append('username', email);
    params.append('password', password);
    params.append('remember_me', String(rememberMe));

    return fetchApi('/auth/login', {
      method: 'POST',
      body: params,
    });
  },

  persistToken: (token: string, rememberMe: boolean = true) => {
    setAuthStorage(token, rememberMe);
  },

  clearToken: () => {
    clearAuthStorage();
  },

  logout: () =>
    fetchApi('/auth/logout', {
      method: 'POST',
    }),

  register: (email: string, password: string) =>
    fetchApi('/auth/register', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  forgotPassword: (email: string) =>
    fetchApi('/auth/forgot-password', {
      method: 'POST',
      body: JSON.stringify({ email }),
    }),

  getMe: () => fetchApi('/auth/me'),

  getSubscription: () => fetchApi('/subscription/me'),

  getProfile: () => fetchApi('/account/profile'),

  updateProfile: (full_name: string) =>
    fetchApi('/account/profile', {
      method: 'POST',
      body: JSON.stringify({ full_name }),
    }),

  changePassword: (current_password: string, new_password: string) =>
    fetchApi('/account/change-password', {
      method: 'POST',
      body: JSON.stringify({ current_password, new_password }),
    }),

  createCheckout: (plan_name: string) =>
    fetchApi('/billing/checkout', {
      method: 'POST',
      body: JSON.stringify({ plan_name }),
    }),

  getBillingHistory: () => fetchApi('/billing/history'),

  refreshBillingStatus: () =>
    fetchApi('/billing/refresh-status', {
      method: 'POST',
    }),

  sendContactMessage: (name: string, email: string, message: string) =>
    fetchApi('/contact', {
      method: 'POST',
      body: JSON.stringify({ name, email, message }),
    }),

  getSummary: () => fetchApi('/account/summary'),

  getValueBets: (days_ahead = 3, min_edge = 2.0, league?: string) => {
    let url = `/bets/value?days_ahead=${days_ahead}&min_edge=${min_edge}`;
    if (league && league !== 'ALL') {
      url += `&league=${league}`;
    }
    return fetchApi(url);
  },

  analyzeBet: (match_id: number, bet_type: string, bankroll: number = 100000) =>
    fetchApi('/bets/analyze', {
      method: 'POST',
      body: JSON.stringify({ match_id, bet_type, bankroll }),
    }),

  getHistory: (
    limit = 50,
    offset = 0,
    status?: string,
    date_from?: string,
    date_to?: string,
    league?: string
  ) => {
    const params = new URLSearchParams();
    params.append('limit', String(limit));
    params.append('offset', String(offset));

    if (status && status !== 'ALL') {
      params.append('status', status);
    }

    if (date_from) {
      params.append('date_from', date_from);
    }

    if (date_to) {
      params.append('date_to', date_to);
    }

    if (league && league !== 'ALL') {
      params.append('league', league);
    }

    return fetchApi(`/history?${params.toString()}`);
  },

  getPerformance: (
    bankroll: number = 100000,
    kelly_f: number = 0.2,
    use_mock: boolean = false
  ) =>
    fetchApi(
      `/performance/backtest?bankroll=${bankroll}&kelly_f=${kelly_f}&use_mock=${use_mock}`
    ),

  getUpcomingAnalytics: (days_ahead = 3) =>
    fetchApi(`/analytics/upcoming?days_ahead=${days_ahead}`),

  getMatchAiSummary: (match_id: number) => {
    const params = new URLSearchParams();
    params.append('match_id', String(match_id));
    return fetchApi(`/analytics/ai-summary?${params.toString()}`);
  },

  getClvHistory: (limit = 50, offset = 0) =>
    fetchApi(`/clv/history?limit=${limit}&offset=${offset}`),

  getClvSummary: () => fetchApi('/clv/summary'),

  getAdminUsers: (limit = 100, offset = 0) =>
    fetchApi(`/admin/users?limit=${limit}&offset=${offset}`),

  getAdminSubscriptions: (limit = 100, offset = 0) =>
    fetchApi(`/admin/subscriptions?limit=${limit}&offset=${offset}`),

  getAdminPayments: (limit = 100, offset = 0) =>
    fetchApi(`/admin/payments?limit=${limit}&offset=${offset}`),

  getAdminContacts: (limit = 100, offset = 0) =>
    fetchApi(`/admin/contact-requests?limit=${limit}&offset=${offset}`),

  updateAdminContactStatus: (
    requestId: number,
    status: 'new' | 'in_progress' | 'done'
  ) =>
    fetchApi(`/admin/contact-requests/${requestId}/status`, {
      method: 'POST',
      body: JSON.stringify({ status }),
    }),

  getAdminContactReplyLink: (requestId: number) =>
    fetchApi(`/admin/contact-requests/${requestId}/reply-link`),

  getAdminSignalsSummary: () => fetchApi('/admin/signals-summary'),

  blockUser: (userId: number) =>
    fetchApi(`/admin/users/${userId}/block`, { method: 'POST' }),

  unblockUser: (userId: number) =>
    fetchApi(`/admin/users/${userId}/unblock`, { method: 'POST' }),

  grantProToUser: (userId: number, days: number = 30) =>
    fetchApi(`/admin/subscriptions/${userId}/grant-pro`, {
      method: 'POST',
      body: JSON.stringify({ days }),
    }),

  // --- Видео-фабрика (Фаза 11) ---
  // Тематики и стили тянем с бэка: хардкод списков на фронте разъезжается
  // с formats.py при добавлении новой тематики.
  getVideoCatalog: () => fetchApi('/video/catalog'),

  getVideoJobs: (status?: string, limit = 24, offset = 0) => {
    const params = new URLSearchParams();
    params.append('limit', String(limit));
    params.append('offset', String(offset));
    if (status && status !== 'all') params.append('status', status);
    return fetchApi(`/video/jobs?${params.toString()}`);
  },

  getVideoJob: (jobId: number) => fetchApi(`/video/jobs/${jobId}`),

  // Создание ролика: только тематика и стиль. null = выбрать случайно.
  // Тема, скрипт, голос, музыка, хук подбираются автоматически.
  createVideoJob: (format: string | null, style: string | null) =>
    fetchApi('/video/jobs/quick', {
      method: 'POST',
      body: JSON.stringify({ format, style }),
    }),

  deleteVideoJob: (jobId: number) =>
    fetchApi(`/video/jobs/${jobId}`, { method: 'DELETE' }),

  retryVideoJob: (jobId: number) =>
    fetchApi(`/video/jobs/${jobId}/retry`, { method: 'POST' }),

  // when: 'now' — ближайшим тиком поллера; 'slot' — в окно PUBLISH_SLOTS.
  publishVideoJob: (jobId: number, platforms: string[], when: 'now' | 'slot' = 'now') =>
    fetchApi(`/video/jobs/${jobId}/publish`, {
      method: 'POST',
      body: JSON.stringify({ platforms, when }),
    }),

  getVideoJobScript: (jobId: number) => fetchApi(`/video/jobs/${jobId}/script`),

  getVideoPublishJobs: (jobId: number) => fetchApi(`/video/jobs/${jobId}/publish-jobs`),

  retryVideoPublishJob: (publishJobId: number) =>
    fetchApi(`/video/publish-jobs/${publishJobId}/retry`, { method: 'POST' }),

  // --- Клипы-хайлайты (Фаза Clips) ---
  getClipMatches: (mode: string = 'recent', limit = 20) =>
    fetchApi(`/video/clips/matches?mode=${mode}&limit=${limit}`),
  getClipsJobs: (mode?: string, limit = 24, offset = 0) => {
    const params = new URLSearchParams();
    params.append('limit', String(limit));
    params.append('offset', String(offset));
    if (mode) params.append('mode', mode);
    return fetchApi(`/video/clips?${params.toString()}`);
  },
  createClipJob: (match_id: number, mode: string = 'recent', platforms: string[] = ['instagram', 'youtube'], auto_approve = false) =>
    fetchApi('/video/clips', {
      method: 'POST',
      body: JSON.stringify({ match_id, mode, platforms, auto_approve }),
    }),
  retryClipJob: (clipId: number) =>
    fetchApi(`/video/clips/${clipId}/retry`, { method: 'POST' }),

  // --- Автопилот ---
  getAutopilot: () => fetchApi('/video/autopilot'),

  toggleAutopilot: (enabled: boolean) =>
    fetchApi('/video/autopilot/toggle', {
      method: 'POST',
      body: JSON.stringify({ enabled }),
    }),

  updateAutopilotSlot: (
    slotId: number,
    data: { enabled?: boolean; slot_time?: string; platforms?: string[]; lead_time_min?: number },
  ) =>
    fetchApi(`/video/autopilot/slots/${slotId}`, {
      method: 'PATCH',
      body: JSON.stringify(data),
    }),

  getAutopilotToday: () => fetchApi('/video/autopilot/today'),

  // --- Системные алерты ---
  getSystemAlerts: (includeResolved = false, limit = 100) => {
    const params = new URLSearchParams();
    params.append('include_resolved', String(includeResolved));
    params.append('limit', String(limit));
    return fetchApi(`/alerts?${params.toString()}`);
  },

  resolveSystemAlert: (alertId: number) =>
    fetchApi(`/alerts/${alertId}/resolve`, { method: 'POST' }),

  
  // Clips v2
  async getLegendaryMatches(decade?: string | null, tag?: string | null) {
    const params = new URLSearchParams();
    if (decade) params.set('decade', decade);
    if (tag) params.set('tag', tag);
    const qs = params.toString();
    return this.get(`/video/clips/legendary${qs ? '?' + qs : ''}`);
  },
  
  async createClipFromUrl(matchId: number, videoUrl: string, platforms: string[], autoApprove: boolean) {
    return this.post('/video/clips/from-url', {
      match_id: matchId,
      video_url: videoUrl,
      platforms,
      auto_approve: autoApprove,
    });
  },

};
