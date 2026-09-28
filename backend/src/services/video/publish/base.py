"""
services/video/publish/base.py — контракты публикации (Фаза 8.3).

ЧИСТЫЙ модуль: dataclass'ы, спеки платформ, валидаторы. Без БД и без сети.

ПОЧЕМУ PublishResult, А НЕ ИСКЛЮЧЕНИЯ (взято из обкатанного TrendGen):
    Сбой одной платформы не должен ронять поллер и не должен мешать второй
    платформе. Ошибка — это ДАННЫЕ (success=False + причина), а не событие
    управления. Исключения оставлены только под инфраструктурные сбои БД.

СПЕКИ ПЛАТФОРМ вынесены сюда, чтобы валидация шла ДО заливки: узнать про
неподходящий битрейт после 40 секунд upload'а — дорого и глупо.
"""
from __future__ import annotations

import logging
import os
import subprocess
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)

# Схема для фиктивных публикаций. Отличает dry-run от реального поста —
# на этом строится защита cleanup (8.5): файлы НЕ удаляем после dry-run.
DRYRUN_URL_PREFIX = "dryrun://"

# --- платформы ---
PLATFORM_YOUTUBE = "youtube"
PLATFORM_INSTAGRAM = "instagram"
ALL_PLATFORMS = (PLATFORM_YOUTUBE, PLATFORM_INSTAGRAM)

# --- статусы VideoPublishJob (совпадают с комментарием в модели) ---
ST_PENDING = "pending"
ST_PUBLISHING = "publishing"
ST_DONE = "done"
ST_FAILED = "failed"
ST_SKIPPED = "skipped"


@dataclass
class PlatformSpec:
    """
    Требования платформы к файлу. Проверяем ДО заливки.

    Значения — консервативные пересечения публичных требований.
    Намеренно мягче формальных лимитов: цель — отсечь заведомый брак
    (мусорный файл, часовое видео), а не воспроизвести валидатор платформы.
    """
    name: str
    max_bytes: int
    max_duration_sec: int
    min_duration_sec: float
    allowed_ext: tuple


SPECS = {
    PLATFORM_YOUTUBE: PlatformSpec(
        name="YouTube Shorts",
        max_bytes=256 * 1024**3,     # формально огромный; реальный предел — время
        max_duration_sec=180,        # Shorts: до 3 минут (иначе обычное видео)
        min_duration_sec=1.0,
        allowed_ext=(".mp4", ".mov"),
    ),
    PLATFORM_INSTAGRAM: PlatformSpec(
        name="Instagram Reels",
        max_bytes=1 * 1024**3,       # 1 GB
        max_duration_sec=90,         # Reels через API: до 90 с
        min_duration_sec=3.0,
        allowed_ext=(".mp4", ".mov"),
    ),
}


@dataclass
class PublishResult:
    """
    Итог попытки публикации. НЕ бросаем исключение на доменной ошибке.

    dry_run=True -> реальный вызов API не делался, external_id синтетический.
    """
    success: bool
    platform: str
    external_id: Optional[str] = None
    external_url: Optional[str] = None
    error: Optional[str] = None
    dry_run: bool = False
    extra: dict = field(default_factory=dict)

    @classmethod
    def ok(cls, platform: str, external_id: str, external_url: str,
           *, dry_run: bool = False, **extra) -> "PublishResult":
        return cls(success=True, platform=platform, external_id=external_id,
                   external_url=external_url, dry_run=dry_run, extra=extra)

    @classmethod
    def fail(cls, platform: str, error: str, *, dry_run: bool = False,
             **extra) -> "PublishResult":
        return cls(success=False, platform=platform, error=error,
                   dry_run=dry_run, extra=extra)


def validate_media_file(path: Optional[str], platform: str,
                        duration_sec: Optional[float] = None) -> list:
    """
    Проверка файла против спеки платформы. Возвращает список проблем
    (пустой = годен). duration_sec=None -> проверка длительности пропускается.
    """
    spec = SPECS.get(platform)
    if spec is None:
        return [f"неизвестная платформа: {platform!r}"]

    problems = []
    if not path:
        return ["media_path пуст"]
    if not os.path.isfile(path):
        return [f"файл не найден на диске: {path}"]

    ext = os.path.splitext(path)[1].lower()
    if ext not in spec.allowed_ext:
        problems.append(f"расширение {ext!r} не поддерживается {spec.name} "
                        f"(нужно {spec.allowed_ext})")

    size = os.path.getsize(path)
    if size == 0:
        problems.append("файл нулевого размера")
    elif size > spec.max_bytes:
        problems.append(f"размер {size/1024**2:.1f}MB > лимита "
                        f"{spec.max_bytes/1024**2:.0f}MB для {spec.name}")

    if duration_sec is not None:
        if duration_sec < spec.min_duration_sec:
            problems.append(f"длительность {duration_sec:.1f}с < минимума "
                            f"{spec.min_duration_sec}с для {spec.name}")
        elif duration_sec > spec.max_duration_sec:
            problems.append(f"длительность {duration_sec:.1f}с > максимума "
                            f"{spec.max_duration_sec}с для {spec.name}")
    return problems


def probe_duration(path: Optional[str], *, timeout: int = 20) -> Optional[float]:
    """
    Длительность видео в секундах через ffprobe. None = определить не удалось.

    None НЕ блокирует публикацию: сбой измерения — не повод срывать постинг.
    Валидатор просто пропустит проверку длительности.
    """
    if not path or not os.path.isfile(path):
        return None
    try:
        p = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "csv=p=0", path],
            capture_output=True, text=True, timeout=timeout, check=False,
        )
        if p.returncode != 0:
            logger.warning("probe_duration: ffprobe rc=%s для %s", p.returncode, path)
            return None
        raw = (p.stdout or "").strip()
        return float(raw) if raw else None
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        logger.warning("probe_duration: %s (%s)", e, path)
        return None


def build_public_url(base_url: str, media_url: Optional[str]) -> Optional[str]:
    """
    Абсолютный HTTPS-URL для Instagram (серверы Meta качают файл сами).

    media_url приходит из роутера в виде '/media/videos/jobs/5/output.mp4'.
    HTTP отвергаем: Meta требует HTTPS.
    """
    if not media_url:
        return None
    base = (base_url or "").rstrip("/")
    if not base.startswith("https://"):
        return None
    return f"{base}/{media_url.lstrip('/')}"
