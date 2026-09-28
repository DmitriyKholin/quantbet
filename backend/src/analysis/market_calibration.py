from __future__ import annotations

import json
import pickle
from pathlib import Path
from typing import Any

from src.utils.logger import logger

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"
CALIBRATORS_PATH = MODELS_DIR / "market_calibrators.pkl"
META_PATH = MODELS_DIR / "market_calibrators_meta.json"

_CALIBRATORS_CACHE: dict[str, Any] | None = None
_META_CACHE: dict[str, Any] | None = None

# Isotonic calibration на маленькой выборке легко переобучается.
# До накопления достаточной settled-истории используем raw probability.
MIN_TOTAL_SAMPLES_TO_ENABLE_CALIBRATION = 1000


def _norm(value: str | None) -> str:
    if value is None:
        return ""
    return str(value).strip().lower()


def _candidate_keys(
    market_type: str | None,
    selection_name: str | None,
    league_code: str | None,
) -> list[str]:
    m = _norm(market_type)
    s = _norm(selection_name)
    l = _norm(league_code)

    keys: list[str] = []

    if m and s and l:
        keys.append(f"league::{m}::{s}::{l}")
    if m and s:
        keys.append(f"global_selection::{m}::{s}")
    if m:
        keys.append(f"global_market::{m}")

    keys.append("global")
    return keys


def _load_calibrators() -> dict[str, Any]:
    global _CALIBRATORS_CACHE

    if _CALIBRATORS_CACHE is not None:
        return _CALIBRATORS_CACHE

    if not CALIBRATORS_PATH.exists():
        _CALIBRATORS_CACHE = {}
        return _CALIBRATORS_CACHE

    try:
        with open(CALIBRATORS_PATH, "rb") as f:
            data = pickle.load(f)
        if not isinstance(data, dict):
            logger.warning("⚠️ market_calibrators.pkl имеет неожиданный формат, игнорируем.")
            data = {}
        _CALIBRATORS_CACHE = data
        return _CALIBRATORS_CACHE
    except Exception as e:
        logger.warning(f"⚠️ Не удалось загрузить calibrators: {e}")
        _CALIBRATORS_CACHE = {}
        return _CALIBRATORS_CACHE


def _load_meta() -> dict[str, Any]:
    global _META_CACHE

    if _META_CACHE is not None:
        return _META_CACHE

    if not META_PATH.exists():
        _META_CACHE = {}
        return _META_CACHE

    try:
        with open(META_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            data = {}
        _META_CACHE = data
        return _META_CACHE
    except Exception as e:
        logger.warning(f"⚠️ Не удалось загрузить meta calibration: {e}")
        _META_CACHE = {}
        return _META_CACHE


def reload_market_calibrators() -> None:
    global _CALIBRATORS_CACHE, _META_CACHE
    _CALIBRATORS_CACHE = None
    _META_CACHE = None
    _load_calibrators()
    _load_meta()


def get_calibration_version() -> str | None:
    meta = _load_meta()
    version = meta.get("version")
    return str(version) if version else None


def _calibration_has_enough_data() -> bool:
    meta = _load_meta()
    stats = meta.get("stats") or {}
    global_stats = stats.get("global") or {}
    samples = int(global_stats.get("samples", 0) or 0)
    return samples >= MIN_TOTAL_SAMPLES_TO_ENABLE_CALIBRATION


def get_calibration_key_used(
    market_type: str | None,
    selection_name: str | None,
    league_code: str | None,
) -> str | None:
    calibrators = _load_calibrators()
    for key in _candidate_keys(market_type, selection_name, league_code):
        if key in calibrators:
            return key
    return None


def calibrate_probability(
    raw_prob: float | None = None,
    market_type: str | None = None,
    selection_name: str | None = None,
    league_code: str | None = None,
    **kwargs,
) -> float:
    if raw_prob is None:
        raw_prob = kwargs.get("raw_model_prob")

    if selection_name is None:
        selection_name = kwargs.get("selection_name")

    if selection_name is None:
        selection_name = kwargs.get("bet_type")

    if market_type is None:
        market_type = kwargs.get("market_type")

    if league_code is None:
        league_code = kwargs.get("league_code")

    try:
        p = float(raw_prob)
    except Exception:
        return raw_prob

    p = max(0.0001, min(0.9999, p))

    if not _calibration_has_enough_data():
        return p

    calibrators = _load_calibrators()

    for key in _candidate_keys(market_type, selection_name, league_code):
        calibrator = calibrators.get(key)
        if calibrator is None:
            continue

        try:
            calibrated = float(calibrator.predict([p])[0])
            return max(0.0001, min(0.9999, calibrated))
        except Exception as e:
            logger.warning(f"⚠️ Ошибка применения calibrator {key}: {e}")
            return p

    return p