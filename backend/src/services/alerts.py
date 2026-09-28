"""Единый вход для системных алертов админки (Фаза 9, приоритет 3).

Зачем отдельный сервис, а не op.insert по месту:
дедупликация. Health-check токенов гоняется по расписанию и без dedup
наплодил бы сотни строк "IG истекает". raise_alert при заданном dedup_key
обновляет активный алерт вместо вставки нового.

Синхронный, как весь проект (SessionLocal, не async). Принимает опциональную
сессию (s = db or SessionLocal()) — тот же контракт, что в publish_job_service:
вызов из поллера переиспользует его транзакцию, вызов из джоба открывает свою.

Категории/severity — см. docstring модели SystemAlert.
"""
from typing import Optional

from src.db.database import SessionLocal
from src.db.models import SystemAlert
from src.utils.time_utils import utc_now


def raise_alert(
    db=None,
    *,
    severity: str,
    category: str,
    title: str,
    message: Optional[str] = None,
    dedup_key: Optional[str] = None,
    meta: Optional[dict] = None,
) -> SystemAlert:
    """Создать/обновить системный алерт.

    dedup_key задан и есть активный (is_resolved=false) алерт с этим ключом
    -> обновляем его (severity/title/message/meta, updated_at=now) вместо дубля.
    dedup_key = None -> всегда новая строка (разовые события: render_fail #id).

    Вызвавший владеет транзакцией: если db передан, commit делает он.
    Если db открыли мы — коммитим и закрываем сами.
    """
    own = db is None
    s = db or SessionLocal()
    try:
        existing = None
        if dedup_key:
            existing = (
                s.query(SystemAlert)
                .filter(
                    SystemAlert.dedup_key == dedup_key,
                    SystemAlert.is_resolved.is_(False),
                )
                .order_by(SystemAlert.id.desc())
                .first()
            )

        if existing is not None:
            existing.severity = severity
            existing.category = category
            existing.title = title
            existing.message = (message or "")[:5000] or None
            existing.meta = meta
            existing.updated_at = utc_now()
            alert = existing
        else:
            alert = SystemAlert(
                severity=severity,
                category=category,
                title=title,
                message=(message or "")[:5000] or None,
                dedup_key=dedup_key,
                meta=meta,
                is_resolved=False,
            )
            s.add(alert)

        if own:
            s.commit()
            s.refresh(alert)
        else:
            s.flush()  # id доступен вызвавшему до его commit
        return alert
    finally:
        if own:
            s.close()


def resolve_alert(db=None, *, dedup_key: str) -> int:
    """Погасить активные алерты по ключу (причина ушла: токен снова жив,
    сутки сбросили квоту). Возвращает число погашенных. Идемпотентно.
    """
    if not dedup_key:
        return 0
    own = db is None
    s = db or SessionLocal()
    try:
        rows = (
            s.query(SystemAlert)
            .filter(
                SystemAlert.dedup_key == dedup_key,
                SystemAlert.is_resolved.is_(False),
            )
            .all()
        )
        now = utc_now()
        for a in rows:
            a.is_resolved = True
            a.resolved_at = now
            a.updated_at = now
        if own:
            s.commit()
        else:
            s.flush()
        return len(rows)
    finally:
        if own:
            s.close()
