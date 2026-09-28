import calendar
import hashlib
import math
import os
from datetime import datetime, timezone
from typing import Any

import redis

from src.config import settings


def _bool_env(name: str, default: bool = True) -> bool:
    value = str(os.getenv(name, str(default))).strip().lower()
    return value in {"1", "true", "yes", "on"}


def _int_env(name: str, default: int) -> int:
    try:
        return int(str(os.getenv(name, default)).strip())
    except Exception:
        return default


def _redis_url() -> str:
    return (
        os.getenv("REDIS_URL")
        or getattr(settings, "REDIS_URL", None)
        or "redis://redis:6379/0"
    )


def _client() -> redis.Redis:
    return redis.Redis.from_url(_redis_url(), decode_responses=True)


def _api_key_fingerprint() -> str:
    key = str(getattr(settings, "ODDS_API_KEY", "") or os.getenv("ODDS_API_KEY", ""))
    if not key:
        return "no_key"
    return hashlib.sha256(key.encode("utf-8")).hexdigest()[:12]


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _prefix() -> str:
    now = _now()
    month = now.strftime("%Y-%m")
    fp = _api_key_fingerprint()
    return f"odds_budget:{fp}:{month}"


def _days_in_month() -> int:
    now = _now()
    return calendar.monthrange(now.year, now.month)[1]


def _today_key() -> str:
    return _now().strftime("%Y-%m-%d")


def _to_int(value: Any, default: int = 0) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except Exception:
        return default


def get_budget_snapshot() -> dict:
    r = _client()
    prefix = _prefix()

    daily_key = f"{prefix}:daily:{_today_key()}"
    monthly_key = f"{prefix}:monthly_local_spent"
    remote_used_key = f"{prefix}:remote_used"
    remote_remaining_key = f"{prefix}:remote_remaining"

    daily_spent = _to_int(r.get(daily_key))
    monthly_local_spent = _to_int(r.get(monthly_key))
    remote_used = _to_int(r.get(remote_used_key))
    remote_remaining_raw = r.get(remote_remaining_key)
    remote_remaining = None if remote_remaining_raw is None else _to_int(remote_remaining_raw)

    monthly_budget = _int_env("ODDS_MONTHLY_BUDGET", 450)
    daily_budget = _int_env("ODDS_DAILY_BUDGET", 12)
    min_remote_remaining = _int_env("ODDS_MIN_REMOTE_REMAINING", 20)

    effective_monthly_spent = max(monthly_local_spent, remote_used)

    return {
        "enabled": _bool_env("ODDS_BUDGET_ENABLED", True),
        "prefix": prefix,
        "date": _today_key(),
        "api_key_fingerprint": _api_key_fingerprint(),
        "daily_spent": daily_spent,
        "daily_budget": daily_budget,
        "monthly_local_spent": monthly_local_spent,
        "remote_used": remote_used,
        "remote_remaining": remote_remaining,
        "effective_monthly_spent": effective_monthly_spent,
        "monthly_budget": monthly_budget,
        "min_remote_remaining": min_remote_remaining,
        "days_in_month": _days_in_month(),
    }


def check_budget(estimated_cost: int = 1) -> tuple[bool, str, dict]:
    estimated_cost = max(1, int(estimated_cost or 1))
    snap = get_budget_snapshot()

    if not snap["enabled"]:
        return True, "budget_disabled", snap

    if snap["daily_spent"] + estimated_cost > snap["daily_budget"]:
        return False, (
            f"daily_budget_exceeded: "
            f"{snap['daily_spent']}+{estimated_cost}>{snap['daily_budget']}"
        ), snap

    if snap["effective_monthly_spent"] + estimated_cost > snap["monthly_budget"]:
        return False, (
            f"monthly_budget_exceeded: "
            f"{snap['effective_monthly_spent']}+{estimated_cost}>{snap['monthly_budget']}"
        ), snap

    remote_remaining = snap["remote_remaining"]
    if remote_remaining is not None:
        if remote_remaining <= snap["min_remote_remaining"]:
            return False, (
                f"remote_remaining_reserve_reached: "
                f"{remote_remaining}<={snap['min_remote_remaining']}"
            ), snap

        if remote_remaining < estimated_cost:
            return False, (
                f"remote_remaining_too_low: "
                f"{remote_remaining}<{estimated_cost}"
            ), snap

    return True, "ok", snap


def record_response(headers: dict | None, estimated_cost: int = 1) -> dict:
    estimated_cost = max(1, int(estimated_cost or 1))
    headers = headers or {}

    r = _client()
    prefix = _prefix()

    daily_key = f"{prefix}:daily:{_today_key()}"
    monthly_key = f"{prefix}:monthly_local_spent"
    remote_used_key = f"{prefix}:remote_used"
    remote_remaining_key = f"{prefix}:remote_remaining"
    last_key = f"{prefix}:last_cost"
    updated_key = f"{prefix}:updated_at"

    last_cost = _to_int(headers.get("x-requests-last"), estimated_cost)
    if last_cost <= 0:
        last_cost = estimated_cost

    remote_used = headers.get("x-requests-used")
    remote_remaining = headers.get("x-requests-remaining")

    pipe = r.pipeline()
    pipe.incrby(daily_key, last_cost)
    pipe.incrby(monthly_key, last_cost)
    pipe.expire(daily_key, 60 * 60 * 48)

    if remote_used is not None:
        pipe.set(remote_used_key, _to_int(remote_used))
    if remote_remaining is not None:
        pipe.set(remote_remaining_key, _to_int(remote_remaining))

    pipe.set(last_key, last_cost)
    pipe.set(updated_key, _now().isoformat())
    pipe.execute()

    return get_budget_snapshot()


def mark_remote_quota_exhausted(headers: dict | None = None) -> dict:
    headers = headers or {}
    r = _client()
    prefix = _prefix()

    remote_used = headers.get("x-requests-used")
    remote_remaining = headers.get("x-requests-remaining")

    pipe = r.pipeline()
    if remote_used is not None:
        pipe.set(f"{prefix}:remote_used", _to_int(remote_used))
    pipe.set(f"{prefix}:remote_remaining", _to_int(remote_remaining, 0))
    pipe.set(f"{prefix}:quota_exhausted_at", _now().isoformat())
    pipe.execute()

    return get_budget_snapshot()


def reset_local_budget_for_current_key() -> None:
    r = _client()
    prefix = _prefix()
    keys = list(r.scan_iter(f"{prefix}:*"))
    if keys:
        r.delete(*keys)
