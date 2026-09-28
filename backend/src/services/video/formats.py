"""
services/video/formats.py — Пресеты ФОРМАТОВ faceless-видео (Фаза 2.1).

Формат = ЧТО за ролик и из какого источника: связывает режим темы (A/B/C,
Фаза 1) с параметрами продакшена (тип фона, профиль голоса, длительность,
раскадровка). Это контракт, на который опираются script_gen (2.4), стили
(2.2), вариативность (2.6) и ffmpeg-сборка (Фаза 3).

Разделение ответственности (важно):
  - ФОРМАТ  = что за ролик + источник + структура сцен (этот файл).
  - СТИЛЬ   = как выглядит (styles.py, 2.2): шрифт/палитра/xfade/оверлеи.
  - ВАРИАТИВНОСТЬ = случайная комбинация стиль/голос/хук/музыка (variety.py, 2.6).
Формат НЕ знает про стиль/хук/музыку — их подмешивает variety на этапе сборки.

Чистые данные + геттеры. Ни БД, ни сети, ни LLM. Импортируется где угодно.
"""
from __future__ import annotations

from typing import Optional

# --- Справочники допустимых значений (для валидации и совместимости фаз) ---

# Режим-источник темы (Фаза 1): A=наша БД, B=RSS, C=банк тем.
SOURCE_MODES = ("A", "B", "C")

# Тип фона (Фаза 3, ffmpeg). generative_gradient — CPU-фолбэк без файлов.
BACKGROUND_TYPES = (
    "stock_video",        # Pexels/Pixabay футаж
    "photo_kenburns",     # фото + zoompan (Ken Burns)
    "chart_overlay",      # график/цифры поверх фона
    "generative_gradient",  # фолбэк: генеративный фон ffmpeg
)

# Абстрактный профиль голоса (Фаза 4, TTS). Конкретный голос выберет variety.py.
VOICE_PROFILES = (
    "confident",   # уверенный (прогнозы)
    "calm",        # спокойный (образование)
    "energetic",   # энергичный (итоги)
    "emotional",   # эмоциональный (реакция)
    "deep",        # глубокий (цитаты)
)

# Приоритет запуска (мастер-план: что делаем на старте, что во 2-ю волну).
PRIORITY_START = "start"
PRIORITY_WAVE2 = "wave2"


# --- Пресеты форматов ---
# scene_plan — раскадровка-СКЕЛЕТ: список ролей сцен. script_gen (2.4) наполнит
# их текстом через LLM. Роли — стабильные ключи, на них опирается сборка.
FORMATS: dict[str, dict] = {
    "top3": {
        "key": "top3",
        "title": "Топ-3 прогноза дня",
        "source_mode": "A",
        "topic_type": "top_value_daily",   # то, что отдаёт topics.fetch_top_value_matches
        "background_type": "stock_video",
        "fallback_background": "generative_gradient",
        "voice_profile": "confident",
        "target_duration_sec": 35,
        "duration_range_sec": (25, 45),
        "priority": PRIORITY_START,
        # Раскадровка "обратный отсчёт 3→2→1": хук, три пика, вывод+CTA.
        "scene_plan": ["hook", "pick_3", "pick_2", "pick_1", "outro_cta"],
        "structure": "countdown_3_2_1",
        "uses_db_numbers": True,   # реальные цифры из БД -> в промпт (не выдумывать!)
    },
    "facts": {
        "key": "facts",
        "title": "Факт / образование",
        "source_mode": "C",
        "topic_type": "football_edu",      # bank_football.fetch_football_topic
        "background_type": "photo_kenburns",
        "fallback_background": "generative_gradient",
        "voice_profile": "calm",
        "target_duration_sec": 30,
        "duration_range_sec": (20, 40),
        "priority": PRIORITY_START,
        # "проблема -> объяснение -> вывод".
        "scene_plan": ["hook", "point_1", "point_2", "takeaway", "outro_cta"],
        "structure": "problem_solution",
        "uses_db_numbers": False,          # образовательный, цифры опциональны
    },
    "results": {
        "key": "results",
        "title": "Итоги недели",
        "source_mode": "A",
        "topic_type": "week_results",      # topics.fetch_week_results
        "background_type": "chart_overlay",
        "fallback_background": "generative_gradient",
        "voice_profile": "energetic",
        "target_duration_sec": 35,
        "duration_range_sec": (25, 45),
        "priority": PRIORITY_START,
        # "итог -> метрики -> геройский пик -> вывод".
        "scene_plan": ["hook", "summary_metrics", "best_pick", "takeaway", "outro_cta"],
        "structure": "recap_metrics",
        "uses_db_numbers": True,
    },
    "reaction": {
        "key": "reaction",
        "title": "Реакция на матч",
        # ПЕРЕРАБОТКА 28.08.2026: формат был про НАС («модель дала прогноз ->
        # так и вышло»), то есть рекламой точности сервиса под видом реакции.
        # Эта драматургия осталась у results, где она уместна. Здесь теперь
        # разбор ЧУЖОГО состоявшегося матча по отчёту из RSS, со стороны.
        "source_mode": "B",
        "topic_type": "match_report_rss",   # rss_sources.fetch_topic(match_report)
        "background_type": "stock_video",
        "fallback_background": "generative_gradient",
        "voice_profile": "emotional",
        "target_duration_sec": 30,
        "duration_range_sec": (20, 40),
        "priority": PRIORITY_WAVE2,
        # Роли сохранены (на них завязаны backgrounds/compose), смысл
        # переосмыслен: prediction = чего ждали, result = что вышло.
        "scene_plan": ["hook", "prediction", "result", "outro_cta"],
        "structure": "fact_result",
        "uses_db_numbers": False,          # факты из отчёта, не из нашей БД
    },
    "quote": {
        "key": "quote",
        "title": "Цитата / мотивация",
        # Раньше facts и quote делили topic_type='educational' и один банк,
        # где 35 тем из 40 были про ставки. Отсюда и однообразие ленты.
        "source_mode": "C",
        "topic_type": "football_quote",    # bank_quotes.fetch_quote_topic
        "background_type": "photo_kenburns",
        "fallback_background": "generative_gradient",
        "voice_profile": "deep",
        "target_duration_sec": 25,
        "duration_range_sec": (15, 35),
        "priority": PRIORITY_WAVE2,
        "scene_plan": ["hook", "quote_body", "takeaway"],
        "structure": "quote",
        "uses_db_numbers": False,
    },    "news_take": {
        "key": "news_take",
        "title": "Разбор новости",
        "source_mode": "B",                 # инфоповод из спортивных RSS
        "topic_type": "news_rss",           # rss_news.fetch_news_topic
        "background_type": "stock_video",
        "fallback_background": "generative_gradient",
        "voice_profile": "energetic",
        "target_duration_sec": 30,
        "duration_range_sec": (20, 40),
        "priority": PRIORITY_START,
        # Новость -> наш угол -> вывод. Роль our_angle и есть УТП формата:
        # чужой инфоповод, но собственная аналитическая трактовка.
        "scene_plan": ["hook", "news_fact", "our_angle", "takeaway", "outro_cta"],
        "structure": "news_angle",
        "uses_db_numbers": False,           # факты из фида, не из нашей БД
    },

}

# Форматы, которые запускаем на СТАРТЕ (мастер-план: top3 + facts + results).
START_FORMATS = tuple(k for k, v in FORMATS.items() if v["priority"] == PRIORITY_START)


def get_format(key: str) -> dict:
    """Пресет формата по ключу. KeyError с внятным текстом, если нет такого."""
    if key not in FORMATS:
        raise KeyError(
            f"Неизвестный формат '{key}'. Доступны: {sorted(FORMATS.keys())}"
        )
    # Возвращаем копию, чтобы вызывающий не мутировал пресет случайно.
    return dict(FORMATS[key])


def list_formats(priority: Optional[str] = None) -> list[str]:
    """
    Список ключей форматов. Если priority задан ('start'/'wave2') — только они.
    """
    if priority is None:
        return sorted(FORMATS.keys())
    return sorted(k for k, v in FORMATS.items() if v["priority"] == priority)


def _validate_presets() -> None:
    """
    Самопроверка целостности пресетов (вызывается в тестах/при импорте вручную).
    Ловит опечатки в справочных значениях до того, как они дойдут до продакшена.
    """
    for key, f in FORMATS.items():
        assert f["key"] == key, f"key-рассинхрон в формате {key}"
        assert f["source_mode"] in SOURCE_MODES, f"{key}: bad source_mode {f['source_mode']}"
        assert f["background_type"] in BACKGROUND_TYPES, f"{key}: bad background_type"
        assert f["fallback_background"] in BACKGROUND_TYPES, f"{key}: bad fallback_background"
        assert f["voice_profile"] in VOICE_PROFILES, f"{key}: bad voice_profile"
        assert f["priority"] in (PRIORITY_START, PRIORITY_WAVE2), f"{key}: bad priority"
        assert isinstance(f["scene_plan"], list) and f["scene_plan"], f"{key}: empty scene_plan"
        lo, hi = f["duration_range_sec"]
        assert lo < f["target_duration_sec"] < hi, f"{key}: target вне duration_range"
