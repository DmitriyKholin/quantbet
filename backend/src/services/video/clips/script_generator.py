"""
QuantBet Clips — генератор сценария для озвучки (с английским юмором).

Принимает:
  - Список моментов с визуальным анализом (VisualAnalysis)
  - Аналитику матча (MatchAnalytics)
  - Транскрипты комментатора

Возвращает:
  - Список сцен для TTS [{narration, duration_hint}, ...]

Стиль: живой, с сарказмом, остроумный — как у английских спортивных комментаторов
(Gary Lineker, Alan Shearer). Баланс драматизма и юмора.
"""
from __future__ import annotations

import json
import logging
from typing import Optional

from src.services.video.llm_client import call_llm
from src.services.video.clips.vision_analyzer import VisualAnalysis
from src.services.video.clips.scorer import MatchAnalytics

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# System промпт — персона комментатора
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """Ты профессиональный спортивный комментатор-аналитик для футбольных хайлайтов (60 секунд).

Твоя задача — описывать то, что происходит на ЭКРАНЕ, синхронно с видео.
Стиль: динамичный, точный, профессиональный — как у комментаторов Match TV или Setanta.

БЮДЖЕТ ВРЕМЕНИ: {target_duration_sec} секунд на весь ролик (включая интро и CTA).
Распредели время так: интро 4-5 сек, моменты по 10-15 сек, CTA 3-4 сек.
Русская речь ≈ 15 символов/секунда. Не переполняй!

КРИТИЧЕСКИ ВАЖНО:
1. СИНХРОНИЗАЦИЯ С ВИДЕО — каждая реплика описывает КОНКРЕТНЫЙ момент на экране
   - "Навес справа от Салаха" — только если на экране действительно навес Салаха
   - "Удар головой!" — только если на экране удар головой
   - НЕ выдумывай действия, которых нет в данных о моменте

2. КОНКРЕТИКА И ТОЧНОСТЬ:
   - Называй игроков по фамилиям (если есть в данных)
   - Указывай зону поля ("штрафная", "левый фланг", "центр")
   - Описывай ТИП действия ("удар в ближний угол", "навес на дальнюю", "подкат")

3. ДИНАМИКА И ТЕМП:
   - Короткие фразы для быстрых моментов: "Проход! Удар! Мимо!"
   - Чуть длиннее для медленных эпизодов: "Контроль мяча в центре. Передача на фланг."
   - Интонация растёт к опасным моментам

4. ПРОФЕССИОНАЛЬНАЯ ТЕРМИНОЛОГИЯ:
   - "Штанга", "перекладина", "девятка", "ближний угол"
   - "Контратака", "позиционная атака", "прострел"
   - "Выход один на один", "рикошет", "добивание"

5. ЭМОЦИИ СОРАЗМЕРНЫ МОМЕНТУ:
   - Гол: "ГО-О-ОЛ! Невероятно!"
   - Опасный момент: "О-о, опасно! Чуть мимо!"
   - Обычная атака: "Атака слева. Навес в штрафную."

ЗАПРЕЩЕНО:
- Выдумывать действия игроков, которых нет в описании момента
- Говорить "игроки борются", "напряжённый момент" без конкретики
- Упоминать ставки, коэффициенты, betting
- Растягивать описание (помни: 60 секунд на весь ролик)

СТРУКТУРА (строгая):
1. Интро (4-5 сек): "Ливерпуль — Манчестер Сити, 3:1. Смотрим ключевые моменты!"
2. Моменты (по 10-15 сек каждый): описание ТОГО, ЧТО НА ЭКРАНЕ, с профессиональным комментарием
3. Аналитика (опционально, 5-7 сек): "По xG 2.1 против 0.8 — ожидаемый результат"
4. CTA (3-4 сек): "Подробная аналитика — на QuantBet"

ОБЩАЯ ДЛИНА НЕ ДОЛЖНА ПРЕВЫШАТЬ {target_duration_sec} СЕК. Лучше короче, чем длиннее.

Возвращай JSON:
{
  "scenes": [
    {
      "type": "intro|moment|analytics|cta",
      "narration": "текст для озвучки",
      "duration_hint": 5.0,
      "visual_cue": "краткое описание того, что должно быть на экране"
    }
  ],
  "total_duration": 60.0
}
"""

# ---------------------------------------------------------------------------
# User промпт — контекст конкретного матча
# ---------------------------------------------------------------------------

def _build_user_prompt(
    home_team: str,
    away_team: str,
    home_score: Optional[int],
    away_score: Optional[int],
    league_name: str,
    match_date: str,
    prob_1: float,
    prob_x: float,
    prob_2: float,
    home_xg: float,
    away_xg: float,
    moments: list[tuple[VisualAnalysis, str]],  # (vision, whisper_text)
) -> str:
    score_str = ""
    if home_score is not None and away_score is not None:
        score_str = f"Счёт: {home_score}:{away_score}"
    
    analytics_str = ""
    if prob_1 > 0:
        analytics_str = f"""
Наша аналитика (модель QuantBet):
  - Вероятности: П1 {prob_1:.0f}% | Х {prob_x:.0f}% | П2 {prob_2:.0f}%
  - xG: {home_xg:.1f} vs {away_xg:.1f}

Эти цифры можно упомянуть коротко в начале или в конце, но не делай из них центр озвучки.
Главное — живое описание моментов.
"""
    
    moments_desc = []
    for i, (vision, whisper) in enumerate(moments, 1):
        humor = f" (Юмор-зацепка: {vision.humor_hook})" if vision.humor_hook else ""
        moments_desc.append(f"""
Момент {i}:
  Тип: {vision.event_type}
  Описание: {vision.description}
  Комментатор сказал: "{whisper[:100]}"
  Ключевые элементы: {', '.join(vision.key_elements)}{humor}
""")
    
    return f"""Генерируй озвучку для ролика-хайлайта.

МАТЧ: {home_team} — {away_team}
Лига: {league_name}
Дата: {match_date}
{score_str}

{analytics_str}

МОМЕНТЫ ДЛЯ ОЗВУЧКИ:
{''.join(moments_desc)}

Создай озвучку: интро (зацепка), описание каждого момента (живо и с юмором),
опционально наша аналитика одной фразой, завершение с призывом к действию.

Общая длительность ~60 секунд. Каждая реплика — естественная речь, как живой разговор.
"""

# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def generate_clips_script(
    analytics: MatchAnalytics,
    moments_with_vision: list[tuple[VisualAnalysis, str]],  # (vision, whisper)
    target_duration_sec: float = 60.0,
) -> Optional[list[dict]]:
    """
    Генерирует сценарий озвучки через LLM.
    
    Args:
        analytics: аналитика матча
        moments_with_vision: список (VisualAnalysis, whisper_text)
    
    Returns:
        Список сцен [{narration, duration_hint, type}, ...] или None
    """
    logger.info(
        "Generating script for %s vs %s (%d moments)",
        analytics.home_team, analytics.away_team, len(moments_with_vision)
    )
    
    user_prompt = _build_user_prompt(
        analytics.home_team,
        analytics.away_team,
        analytics.home_score,
        analytics.away_score,
        analytics.league_name,
        analytics.match_date,
        analytics.prob_1,
        analytics.prob_x,
        analytics.prob_2,
        analytics.home_xg,
        analytics.away_xg,
        moments_with_vision,
    )
    
    try:
        system_with_budget = _SYSTEM_PROMPT.replace(
            "{target_duration_sec}", str(int(target_duration_sec))
        )
        result = call_llm(
            system_prompt=system_with_budget,
            user_prompt=user_prompt,
            temperature=0.88,  # высокая креативность для юмора
            max_tokens=1500,
        )
        
        if not result or not result.get("content"):
            logger.error("Empty response from LLM for script generation")
            return None
        
        # Парсим JSON
        data = json.loads(result["content"])
        scenes = data.get("scenes", [])
        
        if not scenes:
            logger.error("LLM returned empty scenes list")
            return None
        
        # Валидация структуры
        for i, scene in enumerate(scenes):
            if "narration" not in scene:
                logger.warning("Scene %d missing 'narration', skipping", i)
                continue
            scene.setdefault("duration_hint", 8.0)
            scene.setdefault("type", "moment")
        
        logger.info("Generated script: %d scenes, total ~%.0fs", len(scenes), data.get("total_duration", 60))
        return scenes
        
    except Exception as exc:
        logger.exception("Script generation failed: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Фолбэк — простой шаблонный сценарий (если LLM недоступен)
# ---------------------------------------------------------------------------

def generate_fallback_script(
    analytics: MatchAnalytics,
    moments_with_vision: list[tuple[VisualAnalysis, str]],
) -> list[dict]:
    """
    Простой шаблонный сценарий без LLM (фолбэк).
    Используется только если call_llm не работает.
    """
    logger.warning("Using fallback script template (LLM unavailable)")
    
    scenes = []
    
    # Интро
    score = ""
    if analytics.home_score is not None:
        score = f" {analytics.home_score}:{analytics.away_score}"
    
    scenes.append({
        "type": "intro",
        "narration": f"Матч {analytics.home_team} против {analytics.away_team}{score}. Смотрим ключевые моменты.",
        "duration_hint": 5.0,
    })
    
    # Моменты
    for vision, whisper in moments_with_vision:
        # Простое описание без юмора
        narration = vision.description or f"{vision.event_type.replace('_', ' ').title()}."
        scenes.append({
            "type": "moment",
            "narration": narration,
            "duration_hint": 10.0,
        })
    
    # CTA
    scenes.append({
        "type": "cta",
        "narration": "QuantBet — точные прогнозы на футбол. Ссылка в описании.",
        "duration_hint": 5.0,
    })
    
    return scenes
