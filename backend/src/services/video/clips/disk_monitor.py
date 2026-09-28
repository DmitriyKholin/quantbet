"""
QuantBet Clips — мониторинг места на диске.

Отслеживает использование uploads/videos/clips/ и предупреждает
при превышении лимитов.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

_CLIPS_BASE = Path("uploads/videos/clips")
_WARNING_GB = 20   # предупреждение при превышении
_CRITICAL_GB = 30  # критический уровень

def check_disk_usage() -> dict:
    """Проверяет использование диска для clips."""
    stats = {
        "raw_mb": 0.0,
        "state_mb": 0.0,
        "rendered_mb": 0.0,
        "total_mb": 0.0,
        "warning": False,
        "critical": False,
    }
    
    for subdir in ["raw", "state", "rendered"]:
        dir_path = _CLIPS_BASE / subdir
        if not dir_path.exists():
            continue
        
        size_bytes = sum(
            f.stat().st_size for f in dir_path.rglob('*') if f.is_file()
        )
        size_mb = size_bytes / (1024 * 1024)
        stats[f"{subdir}_mb"] = round(size_mb, 2)
        stats["total_mb"] += size_mb
    
    stats["total_mb"] = round(stats["total_mb"], 2)
    total_gb = stats["total_mb"] / 1024
    
    if total_gb > _CRITICAL_GB:
        stats["critical"] = True
        logger.error(
            "CRITICAL: Clips disk usage %.1f GB (limit %d GB)",
            total_gb, _CRITICAL_GB
        )
    elif total_gb > _WARNING_GB:
        stats["warning"] = True
        logger.warning(
            "WARNING: Clips disk usage %.1f GB (threshold %d GB)",
            total_gb, _WARNING_GB
        )
    
    return stats

def log_disk_stats() -> None:
    """Логирует статистику для мониторинга."""
    stats = check_disk_usage()
    logger.info(
        "Clips disk: raw=%.0fMB state=%.0fMB rendered=%.0fMB total=%.0fMB",
        stats["raw_mb"], stats["state_mb"], stats["rendered_mb"], stats["total_mb"]
    )
