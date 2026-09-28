"""
QuantBet Clips — Vision Analyzer (Фаза Clips v2).

Извлекает ключевые кадры из момента и получает описание через GPT-4o-mini.
Используется в новом детекторе для понимания СОДЕРЖИМОГО кадра, а не только
транскрипта комментатора.

Архитектура:
  1. ffmpeg извлекает 3-5 кадров из момента (равномерно распределённые)
  2. Кадры кодируются в base64
  3. GPT-4o-mini (vision) описывает что происходит
  4. Возвращается структурированный JSON с типом события и описанием

Лимиты:
  - Макс 5 кадров на момент (экономия токенов)
  - Разрешение кадра 480p (достаточно для анализа)
  - Timeout 45 сек на один момент
"""
from __future__ import annotations

import base64
import json
import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from src.services.video.llm_client import call_llm
from src.utils.logger import logger as base_logger

logger = logging.getLogger(__name__)

# Сколько кадров извлекаем из одного момента
FRAMES_PER_MOMENT = 4

# Разрешение кадра для анализа (ширина в пикселях)
FRAME_WIDTH = 640

# Timeout на vision-анализ одного момента
VISION_TIMEOUT_SEC = 45

# ---------------------------------------------------------------------------
# Dataclasses
# ---------------------------------------------------------------------------

@dataclass
class VisualAnalysis:
    """Результат vision-анализа момента."""
    event_type: str              # "goal", "near_miss", "save", "foul", "celebration" и т.д.
    description: str             # Живое описание для озвучки
    confidence: float            # 0..1
    key_elements: list[str]      # ["контратака", "удар с лёта", "вратарь в прыжке"]
    humor_hook: Optional[str]    # Саркастичная зацепка (если уместно)

# ---------------------------------------------------------------------------
# Извлечение кадров
# ---------------------------------------------------------------------------

def _extract_frames(
    video_path: str,
    start_sec: float,
    end_sec: float,
    work_dir: Path,
    num_frames: int = FRAMES_PER_MOMENT,
) -> list[Path]:
    """
    Извлекает num_frames равномерно распределённых кадров из момента.
    Возвращает список путей к .jpg файлам.
    """
    work_dir.mkdir(parents=True, exist_ok=True)
    duration = end_sec - start_sec
    
    if duration <= 0:
        logger.warning("Invalid moment duration: %.2f", duration)
        return []
    
    # Вычисляем временные метки кадров
    if num_frames == 1:
        timestamps = [start_sec + duration / 2]
    else:
        step = duration / (num_frames - 1)
        timestamps = [start_sec + i * step for i in range(num_frames)]
    
    frames: list[Path] = []
    
    for i, ts in enumerate(timestamps):
        frame_path = work_dir / f"frame_{i:02d}.jpg"
        
        cmd = [
            "ffmpeg", "-y",
            "-ss", f"{ts:.3f}",
            "-i", video_path,
            "-frames:v", "1",
            "-vf", f"scale={FRAME_WIDTH}:-1",
            "-q:v", "3",
            str(frame_path),
        ]
        
        try:
            subprocess.run(
                cmd,
                capture_output=True,
                timeout=10,
                check=True,
            )
            if frame_path.exists() and frame_path.stat().st_size > 1024:
                frames.append(frame_path)
            else:
                logger.warning("Frame extraction failed or too small: %s", frame_path)
        except Exception as exc:
            logger.error("Failed to extract frame at %.2fs: %s", ts, exc)
    
    return frames

def _encode_image(path: Path) -> str:
    """Кодирует изображение в base64 для vision API."""
    return base64.b64encode(path.read_bytes()).decode("utf-8")

# ---------------------------------------------------------------------------
# Vision промпт
# ---------------------------------------------------------------------------

_SYSTEM_PROMPT = """Ты спортивный комментатор с английским юмором и даром к саркастичной аналитике.
Твоя задача — описать момент из футбольного матча на основе кадров.

Стиль:
- Живой, энергичный, с лёгкой иронией
- Акцент на драматизм и неожиданность
- Остроумные замечания там где уместно (промах, фейл, нелепая ситуация)
- Без банальщины ("игроки борются за мяч") — конкретика и образность

Возвращай JSON:
{
  "event_type": "goal|near_miss|save|foul|celebration|attack|defense|mistake",
  "description": "Краткое живое описание 1-2 предложения для озвучки",
  "confidence": 0.0-1.0,
  "key_elements": ["элемент1", "элемент2"],
  "humor_hook": "саркастичная зацепка или null если не уместна"
}

Примеры описаний:
- "Контратака в три паса, защита спит — гол как по учебнику"
- "Вратарь в прыжке, мяч летит мимо — сантиметры от катастрофы"
- "Красная карточка за такое? Арбитр явно не в настроении"
- "Штанга спасает: удар пушечный, но точности ноль"
"""

def _build_user_prompt(
    home_team: str,
    away_team: str,
    whisper_text: str,
    frame_count: int,
) -> str:
    return f"""Анализируй момент матча {home_team} — {away_team}.

Контекст от комментатора: "{whisper_text}"

Я прикрепил {frame_count} кадров из этого момента (равномерно распределённых по времени).
Опиши что происходит в этот момент. Будь конкретным и остроумным.
"""

# ---------------------------------------------------------------------------
# Основная функция
# ---------------------------------------------------------------------------

def analyze_moment_visual(
    video_path: str,
    start_sec: float,
    end_sec: float,
    home_team: str,
    away_team: str,
    whisper_text: str,
    work_dir: Path,
) -> Optional[VisualAnalysis]:
    """
    Извлекает кадры из момента и получает vision-анализ через LLM.
    
    Args:
        video_path: путь к видео файлу
        start_sec: начало момента
        end_sec: конец момента
        home_team: название команды хозяев
        away_team: название команды гостей
        whisper_text: транскрипт комментатора
        work_dir: рабочая директория для кадров
    
    Returns:
        VisualAnalysis или None если анализ не удался
    """
    logger.info(
        "Vision analysis: %.1f-%.1fs from %s",
        start_sec, end_sec, Path(video_path).name
    )
    
    # 1. Извлекаем кадры
    frames = _extract_frames(video_path, start_sec, end_sec, work_dir)
    
    if not frames:
        logger.warning("No frames extracted, cannot analyze")
        return None
    
    # 2. Кодируем в base64
    encoded_frames = []
    for frame_path in frames:
        try:
            encoded_frames.append(_encode_image(frame_path))
        except Exception as exc:
            logger.error("Failed to encode frame %s: %s", frame_path, exc)
    
    if not encoded_frames:
        logger.warning("No frames encoded, cannot analyze")
        return None
    
    # 3. Собираем промпт
    user_prompt = _build_user_prompt(
        home_team, away_team, whisper_text, len(encoded_frames)
    )
    
    # 4. Вызываем vision LLM
    try:
        # call_llm поддерживает images параметр для vision
        result = call_llm(
            system_prompt=_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            temperature=0.85,
            max_tokens=500,
            images=encoded_frames,  # base64-encoded frames
        )
        
        if not result or not result.get("content"):
            logger.error("Empty response from vision LLM")
            return None
        
        # 5. Парсим JSON
        data = json.loads(result["content"])
        
        return VisualAnalysis(
            event_type=data.get("event_type", "unknown"),
            description=data.get("description", ""),
            confidence=float(data.get("confidence", 0.5)),
            key_elements=data.get("key_elements", []),
            humor_hook=data.get("humor_hook"),
        )
        
    except Exception as exc:
        logger.exception("Vision analysis failed: %s", exc)
        return None

# ---------------------------------------------------------------------------
# Batch анализ для всех моментов
# ---------------------------------------------------------------------------

def batch_analyze_moments(
    video_path: str,
    moments: list[tuple[float, float, str]],  # [(start, end, whisper), ...]
    home_team: str,
    away_team: str,
    work_dir: Path,
) -> dict[int, Optional[VisualAnalysis]]:
    """
    Анализирует несколько моментов из одного видео.
    Возвращает dict {moment_index: VisualAnalysis}.
    """
    results: dict[int, Optional[VisualAnalysis]] = {}
    
    for i, (start, end, whisper) in enumerate(moments):
        moment_dir = work_dir / f"moment_{i}"
        moment_dir.mkdir(parents=True, exist_ok=True)
        
        analysis = analyze_moment_visual(
            video_path, start, end,
            home_team, away_team, whisper,
            moment_dir,
        )
        results[i] = analysis
        
        logger.info(
            "Moment %d/%d: %s (confidence: %.2f)",
            i + 1, len(moments),
            analysis.event_type if analysis else "FAILED",
            analysis.confidence if analysis else 0.0,
        )
    
    return results
