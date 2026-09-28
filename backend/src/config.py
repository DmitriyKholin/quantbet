from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import field_validator


class Settings(BaseSettings):
    APP_ENV: str = "development"

    DATABASE_URL: str
    REDIS_URL: str = "redis://localhost:6379/0"

    FOOTBALL_DATA_API_KEY: str = ""
    ODDS_API_KEY: str = ""
    OPENROUTER_API_KEY: str = ""
    NEWS_API_KEY: str = ""

    # Настройки для авторизации и JWT
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    REMEMBER_ME_EXPIRE_DAYS: int = 30
    CORS_ORIGINS: str = "http://localhost:3000"

    # Billing (YooKassa)
    YOOKASSA_SHOP_ID: str = ""
    YOOKASSA_SECRET_KEY: str = ""

    # Frontend & Контакты & Цены
    FRONTEND_URL: str = "https://quantbet.ru"
    PUBLIC_SUPPORT_EMAIL: str = "support@quantbet.ru"
    PUBLIC_SUPPORT_TELEGRAM: str = "@DmitriyKh0"
    PRO_PLAN_PRICE_RUB: int = 490

    # OAuth Google / Yandex
    GOOGLE_CLIENT_ID: str = ""
    GOOGLE_CLIENT_SECRET: str = ""
    GOOGLE_REDIRECT_URI: str = ""
    YANDEX_CLIENT_ID: str = ""
    YANDEX_CLIENT_SECRET: str = ""
    YANDEX_REDIRECT_URI: str = ""

    # Session / Cookie auth
    COOKIE_AUTH_ENABLED: bool = False
    COOKIE_AUTH_NAME: str = "qb_access_token"
    COOKIE_DOMAIN: str = ""
    COOKIE_SECURE: bool = False
    COOKIE_SAMESITE: str = "lax"

    # SMTP / Email
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USERNAME: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = ""
    SMTP_FROM_NAME: str = "QuantBet"
    SMTP_USE_TLS: bool = True
    SMTP_USE_SSL: bool = False

    # --- Video Factory (branch 2) ---
    # Стоковый футаж/фото (бесплатные API). Заполняются на фазе фона.
    PEXELS_API_KEY: str = ""
    PIXABAY_API_KEY: str = ""
    # TTS-провайдер (сейчас только edge-tts).
    TTS_PROVIDER: str = "edge"
    # Куда складываем собранные .mp4 (относительно /app в контейнере).
    VIDEO_OUTPUT_DIR: str = "uploads/videos"
    # Публикация — заполняются на Фазе 9 (Instagram Graph API / YouTube Data v3).
    INSTAGRAM_ACCESS_TOKEN: str = ""
    INSTAGRAM_BUSINESS_ID: str = ""
    YOUTUBE_CLIENT_SECRET_PATH: str = ""
    YOUTUBE_REFRESH_TOKEN: str = ""

    # --- Фаза 8: публикация (Instagram Reels + YouTube Shorts) ---
    # Публичный базовый URL медиа. Instagram НЕ принимает файл байтами —
    # серверы Meta качают видео сами по HTTPS. Проверено боем:
    # GET https://api.quantbet.ru/media/videos/jobs/5/output.mp4
    #   -> 200 video/mp4 16573734 байт, Range -> 206 + accept-ranges.
    PUBLIC_BASE_URL: str = "https://api.quantbet.ru"

    # YouTube Data API v3, проект quantbet-491315 (своя квота 10000 units/сут,
    # с TrendGen НЕ делим). OAuth consent screen: In production.
    # ВНИМАНИЕ: это НЕ то же, что переменные логина через Google выше
    # (routers/oauth.py, вход пользователей). Имена намеренно разные —
    # перезапись тех переменных сломала бы вход живым пользователям.
    YOUTUBE_CLIENT_ID: str = ""
    YOUTUBE_CLIENT_SECRET: str = ""
    YOUTUBE_REDIRECT_URI: str = ""
    # Категория 17 = Sports. Shorts определяется YouTube автоматически
    # (вертикаль <=60с + #Shorts), отдельного API-флага нет.
    YOUTUBE_CATEGORY_ID: str = "17"
    # Первые заливки — private, публичность включаем осознанно после проверки.
    YOUTUBE_PRIVACY_STATUS: str = "private"

    # Instagram Graph API. Приложение Meta переиспользуем от TrendGen
    # (одно приложение публикует в любое число IG Business аккаунтов),
    # но токен и business_id — СВОИ, под страницу QuantBet.
    META_APP_ID: str = ""
    META_APP_SECRET: str = ""
    META_GRAPH_VERSION: str = "v21.0"
    # INSTAGRAM_ACCESS_TOKEN / INSTAGRAM_BUSINESS_ID объявлены выше (Фаза 0)

    # Главный предохранитель: True = пайплайн прогоняется полностью,
    # но реальные API платформ НЕ вызываются. Выключаем осознанно.
    PUBLISH_DRY_RUN: bool = True
    # Слоты постинга, UTC (МСК = +3): 10:00 / 15:00 / 20:00 МСК
    PUBLISH_SLOTS: str = "07:00,12:00,17:00"
    # Сколько ждать после подтверждения ОБЕИХ платформ перед удалением
    # файлов (IG может докачивать видео уже после ответа API).
    PUBLISH_CLEANUP_GRACE_MIN: int = 15
    # Максимум попыток публикации на платформу (защита от вечных ретраев)
    PUBLISH_MAX_ATTEMPTS: int = 3

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def clean_db_url(cls, v: str) -> str:
        if isinstance(v, str):
            clean = v.encode("ascii", "ignore").decode("ascii")
            return clean.replace('"', "").replace("'", "").strip()
        return v

    @property
    def is_production(self) -> bool:
        return self.APP_ENV.lower() == "production"

    @property
    def effective_cookie_auth_enabled(self) -> bool:
        return self.COOKIE_AUTH_ENABLED or self.is_production

    @property
    def smtp_enabled(self) -> bool:
        return bool(
            self.SMTP_HOST.strip()
            and self.SMTP_PORT
            and self.SMTP_USERNAME.strip()
            and self.SMTP_PASSWORD.strip()
            and self.SMTP_FROM_EMAIL.strip()
        )

    # ИСПРАВЛЕНИЕ: Добавлено extra="ignore", чтобы Pydantic не падал из-за
    # наличия левых/системных переменных в окружении (например, sstats_api_key)
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )


settings = Settings()

# ---------------------------------------------------------------------------
# Авторское право: технические лимиты (Clips pipeline)
# Код-константы, не env — не входят в Settings.
# ---------------------------------------------------------------------------
MAX_CLIP_DURATION_SEC    = 25    # макс длина одного момента, сек
MAX_TOTAL_CLIPS          = 4     # макс моментов в ролике
MAX_TOTAL_RAW_SEC        = 70    # суммарно исходного материала в финале ≤70 сек (≤14% от 8 мин)
FINAL_TARGET_SEC         = 55    # целевая длина финального ролика (Shorts ≤60)
MIN_ORIGINAL_CONTENT_PCT = 0.30  # ≥30% ролика — наш контент (intro + оверлеи + CTA)
