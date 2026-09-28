from typing import Any
import copy
import re

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

try:
    from src.db.session import get_db
except Exception:
    from src.db.database import get_db


router = APIRouter(prefix="/breakdowns", tags=["breakdowns"])


def _as_dict(row: Any) -> dict[str, Any]:
    return dict(row._mapping)


def _pick(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        value = data.get(key)
        if value is not None:
            return value
    return default

BAD_BREAKDOWN_HEADINGS = {
    "источник",
    "что произошло",
    "почему это важно",
    "почему это стоит смотреть",
    "почему это стоит смотреть?",
    "главный нерв",
    "логичные сценарии",
    "что дальше",
    "контекст",
    "вывод",
    "итог",
}

BAD_BREAKDOWN_PREFIXES = (
    "источник:",
    "источник -",
    "источник —",
)


def _clean_public_breakdown_text(value: Any) -> Any:
    if not isinstance(value, str):
        return value

    cleaned: list[str] = []

    for raw_line in value.splitlines():
        line = raw_line.strip()

        if not line:
            cleaned.append(raw_line)
            continue

        normalized = re.sub(r"^#{1,6}\s+", "", line)
        normalized = re.sub(r"^\*\*(.+?)\*\*$", r"\1", normalized)
        normalized = normalized.strip()
        normalized_cmp = normalized.rstrip(":：").strip().lower()

        if normalized_cmp in BAD_BREAKDOWN_HEADINGS:
            continue

        if normalized_cmp.startswith(BAD_BREAKDOWN_PREFIXES):
            continue

        cleaned.append(raw_line)

    result = "\n".join(cleaned)
    result = re.sub(r"\n{3,}", "\n\n", result).strip()
    return result


def _clean_public_data_json(data_json: Any) -> dict[str, Any]:
    if not isinstance(data_json, dict):
        return {}

    public_json = copy.deepcopy(data_json)

    for key in (
        "source_name",
        "source_title",
        "source_url",
        "source",
        "rss_source",
        "rss_url",
        "original_url",
    ):
        public_json.pop(key, None)

    payload = public_json.get("payload")
    if isinstance(payload, dict):
        for key in (
            "source_name",
            "source_title",
            "source_url",
            "source",
            "rss_source",
            "rss_url",
            "original_url",
        ):
            payload.pop(key, None)

    article = public_json.get("article")
    if isinstance(article, dict):
        for key in ("content", "body", "excerpt", "summary", "verdict"):
            if key in article:
                article[key] = _clean_public_breakdown_text(article[key])

        for key in (
            "source_name",
            "source_title",
            "source_url",
            "source",
            "rss_source",
            "rss_url",
            "original_url",
        ):
            article.pop(key, None)

    for key in ("content", "body", "excerpt", "summary", "verdict"):
        if key in public_json:
            public_json[key] = _clean_public_breakdown_text(public_json[key])

    return public_json


def _row_to_public(row: Any) -> dict[str, Any]:
    data = _as_dict(row)
    data_json = data.get("data_json") or data.get("data") or {}

    if not isinstance(data_json, dict):
        data_json = {}

    article = data_json.get("article") if isinstance(data_json.get("article"), dict) else {}
    payload = data_json.get("payload") if isinstance(data_json.get("payload"), dict) else {}

    title = _pick(data, "title", default=None) or article.get("title") or data_json.get("title")
    excerpt = _pick(data, "excerpt", "summary", default=None) or article.get("excerpt") or data_json.get("excerpt")
    content = _pick(data, "content", "body", default=None) or article.get("content") or data_json.get("content")
    verdict = _pick(data, "verdict", default=None) or article.get("verdict") or data_json.get("verdict")

    content = _clean_public_breakdown_text(content)
    excerpt = _clean_public_breakdown_text(excerpt)
    verdict = _clean_public_breakdown_text(verdict)
    public_data_json = _clean_public_data_json(data_json)

    article_type = (
        data_json.get("article_type")
        or payload.get("article_type")
        or data.get("article_type")
    )

    content_source = (
        data_json.get("content_source")
        or payload.get("content_source")
        or data.get("content_source")
    )

    source_name = (
        data_json.get("source_name")
        or payload.get("source_name")
        or data.get("source_name")
    )

    source_title = (
        data_json.get("source_title")
        or payload.get("source_title")
        or data.get("source_title")
    )

    source_url = (
        data_json.get("source_url")
        or payload.get("source_url")
        or data.get("source_url")
    )

    published_at = (
        data_json.get("published_at")
        or payload.get("published_at")
        or data.get("published_at")
    )

    seo_keywords = (
        data_json.get("seo_keywords")
        or article.get("seo_keywords")
        or []
    )

    return {
        "id": data.get("id"),
        "match_id": data.get("match_id"),
        "slug": data.get("slug"),
        "title": title,
        "excerpt": excerpt,
        "content": content,
        "verdict": verdict,
        "status": data.get("status"),
        "created_at": data.get("created_at"),
        "updated_at": data.get("updated_at"),
        "data_json": public_data_json,
        "article_type": article_type,
        "content_source": content_source,
        "source_name": None,
        "source_title": None,
        "source_url": None,
        "published_at": published_at,
        "seo_keywords": seo_keywords,
    }


@router.get("")
def list_breakdowns(
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=5000),
):
    rows = db.execute(
        text(
            """
            select *
            from breakdowns
            where status = 'published'
            order by created_at desc
            limit :limit
            """
        ),
        {"limit": limit},
    ).fetchall()

    return [_row_to_public(row) for row in rows]


@router.get("/{slug}")
def get_breakdown(slug: str, db: Session = Depends(get_db)):
    row = db.execute(
        text(
            """
            select *
            from breakdowns
            where slug = :slug
              and status in ('published', 'archived')
            limit 1
            """
        ),
        {"slug": slug},
    ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Breakdown not found")

    public = _row_to_public(row)

    # Related: свежие статьи того же типа, исключая текущую (для перелинковки).
    try:
        related_rows = db.execute(
            text(
                """
                select slug, title
                from breakdowns
                where status = 'published'
                  and slug != :slug
                  and coalesce(data_json->>'article_type', split_part(slug, '-', 1))
                      = coalesce(:atype, split_part(:slug, '-', 1))
                order by created_at desc
                limit 6
                """
            ),
            {"slug": slug, "atype": public.get("article_type")},
        ).fetchall()
        public["related"] = [
            {"slug": r.slug, "title": r.title} for r in related_rows
        ]
    except Exception:
        public["related"] = []

    return public
