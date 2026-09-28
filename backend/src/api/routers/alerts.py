"""
Роутер системных алертов для админки (Фаза 9).

Все эндпоинты под require_admin — это операционная телеметрия платформы
(протухшие токены, квоты, провалы публикаций), не для публичного доступа.

Пишет алерты сервис src/services/alerts.py (raise_alert/resolve_alert).
Здесь только чтение активных + ручное гашение (resolve) из панели.
"""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from src.api.deps import get_db, require_admin
from src.db.models import User, SystemAlert
from src.schemas.video_schemas import SystemAlertOut
from src.services.alerts import resolve_alert

router = APIRouter(prefix="/alerts", tags=["System Alerts"])


@router.get(
    "",
    response_model=list[SystemAlertOut],
    summary="Список алертов (по умолчанию только активные)",
)
def list_alerts(
    include_resolved: bool = Query(False, description="Показать и погашенные"),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[SystemAlert]:
    """Активные алерты для панели. Сортировка: severity(critical>warning) внутри
    свежести. meta содержит remediation — инструкцию как починить (напр. токен)."""
    q = db.query(SystemAlert)
    if not include_resolved:
        q = q.filter(SystemAlert.is_resolved == False)  # noqa: E712
    rows = q.order_by(SystemAlert.created_at.desc()).limit(limit).all()
    # critical наверх, не ломая общий свежий порядок
    rows.sort(key=lambda a: 0 if a.severity == "critical" else 1)
    return rows


@router.post(
    "/{alert_id}/resolve",
    response_model=SystemAlertOut,
    summary="Погасить алерт вручную из панели",
)
def resolve_alert_by_id(
    alert_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> SystemAlert:
    """Ручное гашение. Если у алерта есть dedup_key — гасим по нему (все дубли
    одной причины), иначе гасим одну строку по id."""
    alert = db.get(SystemAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail=f"SystemAlert id={alert_id} не найден")
    if alert.dedup_key:
        resolve_alert(db, dedup_key=alert.dedup_key)
    else:
        from src.db.models import utc_now
        alert.is_resolved = True
        alert.resolved_at = utc_now()
        db.commit()
    db.refresh(alert)
    return alert
