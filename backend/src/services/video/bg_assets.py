"""
services/video/bg_assets.py — Гербы (логотипы) клубов через TheSportsDB (free API).

ЗАЧЕМ: сток не даёт стабильно «тот самый клуб» в фоне (приёмка 20260821 это
доказала — фон = generic-футбол). Идентичность конкретного клуба даёт ГЕРБ:
реальный badge команды поверх фона + оверлей с матчем/коэффициентом = зритель
считывает «АТЛЕТИК — СЕВИЛЬЯ» на 100% точно, независимо от фона.

Источник: TheSportsDB free (/api/v1/json/3/). Разведка 20260821: badge=YES для
всех наших клубов (La Liga/Serie A/…), поиск по каноничным именам из
backgrounds.canon_team совпадает 1:1 (Atletico Madrid, Athletic Bilbao, Torino…).

Кэш: assets/teams/{slug}.png (persistent, вне job-папок, переиспользуется).
Скачали один раз — навсегда. Повторный вызов = 0 сети.

Graceful: не нашли команду / нет badge / сеть упала -> None. Оверлей (compose)
просто пропустит лого, ролик соберётся как раньше. Ни БД, ни нашего API.
"""
from __future__ import annotations

import logging
import os
import re
import unicodedata
from typing import Optional

import httpx

logger = logging.getLogger(__name__)

_API = "https://www.thesportsdb.com/api/v1/json/3/searchteams.php"
_HTTP_TIMEOUT = 15.0
_DOWNLOAD_TIMEOUT = 30.0

# Банк гербов (persistent). Относительно корня проекта (cwd scheduler=/opt/quantbet).
TEAM_LOGO_DIR = "assets/teams"


class LogoError(RuntimeError):
    """Ошибка получения герба (обычно проглатывается -> None)."""


def _slug(name: str) -> str:
    """Безопасное имя файла: 'Atlético Madrid' -> 'atletico_madrid'."""
    if not name:
        return "unknown"
    # снимаем диакритику (é -> e)
    n = unicodedata.normalize("NFKD", name)
    n = "".join(c for c in n if not unicodedata.combining(c))
    n = n.lower().strip()
    n = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
    return n or "unknown"


def _ensure_dir(path: str) -> None:
    os.makedirs(os.path.abspath(path), exist_ok=True)


def _valid_file(path: str, min_bytes: int = 256) -> bool:
    return os.path.exists(path) and os.path.getsize(path) >= min_bytes


def _download(url: str, dest: str) -> None:
    """Потоковое скачивание во .part -> атомарный replace."""
    _ensure_dir(os.path.dirname(os.path.abspath(dest)))
    tmp = dest + ".part"
    try:
        with httpx.stream("GET", url, timeout=_DOWNLOAD_TIMEOUT,
                          follow_redirects=True) as r:
            r.raise_for_status()
            with open(tmp, "wb") as f:
                for chunk in r.iter_bytes(chunk_size=32768):
                    if chunk:
                        f.write(chunk)
        if not _valid_file(tmp):
            raise LogoError(f"скачанный герб пуст: {url}")
        os.replace(tmp, dest)
    except Exception as e:  # noqa: BLE001
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        raise LogoError(f"logo download failed {url}: {e}") from e


def get_team_logo(
    team_name: str,
    *,
    expected_league: Optional[str] = None,
) -> Optional[str]:
    """
    Возвращает путь к PNG-гербу команды (assets/teams/{slug}.png) или None.

    team_name       — каноничное имя (backgrounds.canon_team): 'Atletico Madrid'.
    expected_league — опц. фрагмент названия лиги для защиты от однофамильцев
                      (напр. 'La Liga' / 'Serie A'). Если задан и не совпал у
                      найденной команды -> считаем промахом (None).

    Кэш на диске: если файл уже есть -> сразу путь (0 сети). Все ошибки
    (нет команды / нет badge / сеть) -> None (graceful, оверлей пропустит лого).
    """
    if not team_name or not team_name.strip():
        return None

    slug = _slug(team_name)
    cached = os.path.join(TEAM_LOGO_DIR, f"{slug}.png")
    if _valid_file(cached):
        return cached

    # --- запрос к TheSportsDB ---
    try:
        r = httpx.get(_API, params={"t": team_name}, timeout=_HTTP_TIMEOUT,
                      follow_redirects=True)
        r.raise_for_status()
        teams = (r.json() or {}).get("teams") or []
    except Exception as e:  # noqa: BLE001
        logger.warning("bg_assets: TheSportsDB search failed t=%r: %s", team_name, e)
        return None

    if not teams:
        logger.info("bg_assets: команда не найдена: %r", team_name)
        return None

    # выбор команды: при заданной лиге — первый матч по лиге, иначе первый
    chosen = teams[0]
    if expected_league:
        el = expected_league.lower()
        match = next(
            (t for t in teams if el in str(t.get("strLeague") or "").lower()),
            None,
        )
        if match is None:
            logger.info(
                "bg_assets: %r найдено, но лига не совпала (ждали ~%r, у топа %r) -> None",
                team_name, expected_league, teams[0].get("strLeague"),
            )
            return None
        chosen = match

    url = chosen.get("strBadge") or chosen.get("strLogo")
    if not url:
        logger.info("bg_assets: у %r нет badge/logo -> None", team_name)
        return None

    try:
        _download(url, cached)
    except LogoError as e:
        logger.warning("bg_assets: скачивание герба %r упало: %s", team_name, e)
        return None

    logger.info("bg_assets: герб %r -> %s", team_name, cached)
    return cached


def get_match_logos(ctx: Optional[dict]) -> tuple[Optional[str], Optional[str]]:
    """
    Удобная обёртка для compose: из match_ctx достаёт гербы обеих команд.
    Возвращает (home_logo_path|None, away_logo_path|None).

    Использует home_q/away_q (каноничные) + league для верификации.
    Любой промах -> None у соответствующей стороны (оверлей нарисует что есть).
    """
    if not isinstance(ctx, dict):
        return None, None
    league = ctx.get("league")  # 'Primera Division'/'Serie A' — фрагмент для сверки
    # Примечание: у нас league_name = 'Primera Division', а в TheSportsDB
    # 'Spanish La Liga'. Прямая сверка не совпадёт -> лигу как фильтр НЕ навязываем
    # (имена команд уникальны в наших лигах). Оставляем expected_league=None,
    # полагаясь на точность каноничного имени (разведка: 6/6 верных попаданий).
    home = get_team_logo(ctx.get("home_q") or "")
    away = get_team_logo(ctx.get("away_q") or "")
    return home, away
