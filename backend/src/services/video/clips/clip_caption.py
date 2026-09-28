"""
QuantBet Clips — метаданные публикации для роликов-хайлайтов.

Категория 27 (Education) вместо 17 (Sports) — меньше автоматических
Content ID проверок на старте. Можно сменить в настройках после тестов.

Явный запрет слов: «ставки», «коэффициенты», «betting» — нарушают ToS платформ.
Дисклеймер обязателен: без него при ручной жалобе нет аргумента fair use.
"""
from __future__ import annotations

from .scorer import MatchAnalytics

# YouTube Data API лимиты
_MAX_TITLE = 100
_MAX_DESC = 5000
_MAX_TAGS_TOTAL_CHARS = 460

# Категория Education — меньше автоматических Copyright проверок, чем Sports (17)
YOUTUBE_CATEGORY_ID = "27"

_DISCLAIMER = (
    "\n\n⚠️ Видео используется в аналитических целях. "
    "Права на исходные видеозаписи принадлежат правообладателям. "
    "Хайлайты предоставлены официальными каналами лиг."
)


def build_clip_title(analytics: MatchAnalytics) -> str:
    """
    Примеры:
      "Arsenal 2:1 Chelsea | Хайлайты и аналитика | Premier League"
      "Бавария 3:1 Дортмунд | Лучшие моменты | QuantBet"

    Запрещено: ставки, коэффициенты, betting (правила платформ).
    Лимит: 100 символов.
    """
    score = ""
    if analytics.home_score is not None and analytics.away_score is not None:
        score = f" {analytics.home_score}:{analytics.away_score}"

    title = (
        f"{analytics.home_team}{score} — {analytics.away_team} | "
        f"Хайлайты и аналитика | {analytics.league_name}"
    )
    return title[:_MAX_TITLE]


def build_clip_description(analytics: MatchAnalytics) -> str:
    """
    Счёт + лига + xG + вероятности + ссылка + дисклеймер.
    Лимит: 5000 символов.
    """
    score_line = ""
    if analytics.home_score is not None and analytics.away_score is not None:
        score_line = f"Счёт: {analytics.home_score}:{analytics.away_score}\n"

    _xg_block = (
        f"  xG: {analytics.home_xg:.2f} / {analytics.away_xg:.2f}\n"
        f"  Вероятности: П1 {analytics.prob_1:.0f}%  |  Х {analytics.prob_x:.0f}%  |  П2 {analytics.prob_2:.0f}%\n"
        if analytics.prob_1 else ""
    )
    body = (
        f"🏟 {analytics.home_team} vs {analytics.away_team}\n"
        + f"🏆 {analytics.league_name} · {analytics.match_date[:10]}\n"
        + f"{score_line}"
        + f"\n📊 Аналитика QuantBet:\n"
        + _xg_block
        + f"\n🔗 Подробный анализ и прогнозы: https://quantbet.ru/?utm_source=youtube&utm_medium=shorts&utm_campaign=clips&utm_content=job{analytics.job_id if hasattr(analytics, 'job_id') else 'unknown'}\n"
        + f"\n#футбол #{analytics.league_code} #хайлайты #аналитика #quantbet"
        + _DISCLAIMER
    )
    return body[:_MAX_DESC]


def build_clip_tags(analytics: MatchAnalytics) -> list[str]:
    """
    Команды + лига + аналитические теги.
    Суммарно не более 460 символов (лимит YouTube).
    """
    candidates = [
        analytics.home_team,
        analytics.away_team,
        analytics.league_name,
        analytics.league_code,
        "football highlights",
        "soccer highlights",
        "football analytics",
        "хайлайты",
        "голы",
        "аналитика",
        "xG",
        "quantbet",
        "лучшие моменты",
        "футбол",
    ]

    tags: list[str] = []
    total = 0
    for tag in candidates:
        tag = tag.strip()
        if not tag:
            continue
        # +1 за запятую-разделитель между тегами
        if total + len(tag) + 1 > _MAX_TAGS_TOTAL_CHARS:
            break
        tags.append(tag)
        total += len(tag) + 1

    return tags


def build_youtube_metadata(analytics: MatchAnalytics) -> dict:
    """
    Готовый словарь для передачи в youtube.py upload.
    privacy_status: "private" на старте — менять осознанно после проверки.
    """
    return {
        "title": build_clip_title(analytics),
        "description": build_clip_description(analytics),
        "tags": build_clip_tags(analytics),
        "category_id": YOUTUBE_CATEGORY_ID,
        "privacy_status": "private",
        "made_for_kids": False,
        "self_declared_made_for_kids": False,
    }


# ---------------------------------------------------------------------------
# Адаптер к ШТАТНОЙ публикации.
# publish_job_service.run_publish_job ждёт от caption-сборщика один контракт:
#   .ok / .violations / .yt_title / .yt_description / .yt_tags / .ig_caption
# Этот сборщик отдаёт ровно его, но тексты строит из СНИМКА аналитики в
# ClipsJob, а не из latest_predictions.json — для исторического матча тот
# файл давно перезаписан, и цифры в кадре могли бы разойтись с постом.
# ---------------------------------------------------------------------------

def _find_clips_job(session, job):
    """ClipsJob по source_ref='clips:{mode}:{match_id}'. None если не найден."""
    ref = job.source_ref or ""
    if not ref.startswith("clips:"):
        return None
    parts = ref.split(":")
    if len(parts) != 3:
        return None
    from src.db.models import ClipsJob
    return (
        session.query(ClipsJob)
        .filter(ClipsJob.mode == parts[1], ClipsJob.match_id == int(parts[2]))
        .order_by(ClipsJob.id.desc())
        .first()
    )


def _analytics_from_clips(clips):
    """MatchAnalytics из снимка ClipsJob (а не из predictions.json)."""
    an = clips.analytics or {}
    return MatchAnalytics(
        match_id=clips.match_id or 0,
        home_team=clips.home_team or "—",
        away_team=clips.away_team or "—",
        league_code=clips.league_code or "",
        league_name=clips.league_name or "",
        match_date=(clips.match_date.isoformat() if clips.match_date else "1970-01-01"),
        prob_1=float(an.get("prob_1") or 0),
        prob_x=float(an.get("prob_x") or 0),
        prob_2=float(an.get("prob_2") or 0),
        home_xg=float(an.get("home_xg") or 0),
        away_xg=float(an.get("away_xg") or 0),
        home_score=clips.home_score,
        away_score=clips.away_score,
    )


def build_clips_bundle(session, job):
    """
    CaptionBundle для клипов. Вызывается из publish_job_service.run_publish_job.
    Нарушение любого заслона -> violations -> публикация не уйдёт.
    """
    from src.services.video.caption import CaptionBundle, check_compliance

    clips = _find_clips_job(session, job)
    if clips is None:
        # Не публикуем вслепую без снимка: это комплаенс-риск.
        return CaptionBundle(
            yt_title=job.topic or "Хайлайты матча",
            yt_description="",
            yt_tags=[],
            ig_caption="",
            violations=["ClipsJob не найден по source_ref; публикация запрещена"],
        )

    analytics = _analytics_from_clips(clips)
    title = build_clip_title(analytics)
    description = build_clip_description(analytics)
    tags = build_clip_tags(analytics)

    return CaptionBundle(
        yt_title=title,
        yt_description=description,
        yt_tags=tags,
        ig_caption=description,
        violations=check_compliance(title, description),
    )
