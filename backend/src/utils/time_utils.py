from datetime import datetime, timezone

def utc_now() -> datetime:
    """Возвращает текущее время с явным указанием UTC."""
    return datetime.now(timezone.utc)

def ensure_utc(dt: datetime) -> datetime:
    """Гарантирует, что объект datetime является timezone-aware UTC."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)

def to_naive(dt: datetime) -> datetime:
    """Конвертирует в naive datetime для совместимости со старыми библиотеками, если нужно."""
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt