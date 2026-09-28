"""
tests/video/test_wave2_formats.py — тесты WAVE2-форматов reaction/quote (Фаза 2.3b).

Закрепляют:
  - reaction (source_mode A, uses_db_numbers=True): реальные числа прогноза в
    промпте (анти-галлюцинация, образец top3/results); результат подставляется
    если передан, НЕ выдумывается если нет.
  - quote (source_mode C, uses_db_numbers=False): тема в промпте, без числового
    блока (образец facts).
  - регистрация обоих в PROMPT_BUILDERS.

БЕЗ LLM и БЕЗ БД (dry_run=True + чистые build). Запуск:
    docker compose exec -T scheduler bash -c 'cd /app && python -m pytest src/tests/video/ -q'
"""
from __future__ import annotations

import pytest

from src.services.video import script_gen
from src.services.video import variety as variety_mod
from src.services.video.prompts import reaction, quote, get_prompt_builder, PROMPT_BUILDERS


# ---------- фикстуры данных ----------

def _topic_reaction_with_result():
    """Прогноз + результат (матч сыгран)."""
    return {
        "topic_type": "top_value_daily",
        "items": [
            {
                "match_name": "Real Madrid vs Barcelona",
                "selection_name": "Real Madrid",
                "available_odd": 1.85,
                "edge_pct": 7.4,
                "our_prob_pct": 61.2,
                "league_name": "La Liga",
                "final_score": "2:1",
                "result_hit": True,
            }
        ],
    }


def _topic_reaction_no_result():
    """Прогноз без результата (матч ещё не сыгран)."""
    return {
        "topic_type": "top_value_daily",
        "items": [
            {
                "match_name": "Inter vs Milan",
                "selection_name": "Inter",
                "available_odd": 2.10,
                "edge_pct": 5.0,
                "our_prob_pct": 52.3,
            }
        ],
    }


# ======================================================================
# reaction — анти-галлюцинация чисел прогноза
# ======================================================================

def test_reaction_build_has_all_roles():
    system, user = reaction.build(
        _topic_reaction_with_result(),
        {"hook_text": "Мы говорили про это.", "structure": "fact_result"},
        None,
    )
    for role in ("hook", "prediction", "result", "outro_cta"):
        assert role in user
    assert "scenes" in system and "bg_keywords" in system


def test_reaction_prediction_numbers_exact():
    _, user = reaction.build(_topic_reaction_with_result(), {}, None)
    assert "1.85" in user          # коэффициент точь-в-точь
    assert "7.4%" in user          # edge_pct через _pct_ready
    assert "61.2%" in user         # our_prob_pct через _pct_ready
    assert "Real Madrid" in user
    assert "La Liga" in user


def test_reaction_result_block_when_settled():
    _, user = reaction.build(_topic_reaction_with_result(), {}, None)
    assert "2:1" in user
    assert "ЗАШЛА" in user          # result_hit=True


def test_reaction_no_result_does_not_invent():
    """Результата нет -> блок результата не выдумывает счёт/исход."""
    _, user = reaction.build(_topic_reaction_no_result(), {}, None)
    # числа прогноза есть
    assert "2.1" in user and "Inter" in user
    # но нет выдуманного счёта — есть честная формулировка ожидания
    assert "ожидани" in user.lower() or "не передан" in user.lower()


def test_reaction_empty_topic_is_safe():
    _, user = reaction.build({}, {}, None)
    assert "{" not in user.replace("{json_contract}", "")  # без сырых плейсхолдеров
    assert user.strip() != ""


def test_reaction_pct_helpers():
    assert reaction._pct_ready(7.4) == "7.4%"
    assert reaction._pct_ready(66) == "66%"
    assert reaction._pct(0.5) == "50%"       # legacy доля -> домножение
    assert reaction._pct(10) == "10%"
    assert reaction._pct("N/A") == "N/A"


def test_reaction_truthy_helper():
    assert reaction._truthy(True) is True
    assert reaction._truthy(1) is True
    assert reaction._truthy("win") is True
    assert reaction._truthy(0) is False
    assert reaction._truthy("no") is False


# ======================================================================
# quote — образовательный, без чисел
# ======================================================================

def test_quote_build_has_all_roles_and_theme():
    system, user = quote.build(
        {"topic": "Дисциплина важнее одной ставки"},
        {"hook_text": "Останови руку.", "structure": "quote"},
        None,
    )
    for role in ("hook", "quote_body", "takeaway"):
        assert role in user
    assert "Дисциплина важнее одной ставки" in user
    assert "Останови руку." in user
    assert "scenes" in system


def test_quote_no_theme_is_safe():
    _, user = quote.build({}, {}, None)
    assert user.strip() != ""
    # без числового блока (не образец results)
    assert "СТАТИСТИКА" not in user.upper()


def test_quote_reads_quote_key():
    _, user = quote.build({"quote": "Терпение — тоже стратегия."}, {}, None)
    assert "Терпение — тоже стратегия." in user


# ======================================================================
# интеграция через script_gen(dry_run) + реестр
# ======================================================================

def test_generate_script_dry_run_reaction_has_numbers():
    out = script_gen.generate_script(
        "reaction", _topic_reaction_with_result(), dry_run=True, seed=3,
    )
    assert out["dry_run"] is True
    assert out["format"] == "reaction"
    assert "1.85" in out["user_prompt"]
    assert "Real Madrid" in out["user_prompt"]
    # variety под reaction: voice_profile из формата = emotional
    assert out["variety"]["voice_profile"] == "emotional"
    assert out["variety"]["style"] in variety_mod.styles_mod.list_styles()


def test_generate_script_dry_run_quote():
    out = script_gen.generate_script(
        "quote", {"topic": "Банкролл-менеджмент за 25 секунд"},
        dry_run=True, seed=9,
    )
    assert out["dry_run"] is True
    assert out["format"] == "quote"
    assert "Банкролл-менеджмент за 25 секунд" in out["user_prompt"]
    assert out["variety"]["voice_profile"] == "deep"


def test_wave2_builders_registered():
    for fk in ("reaction", "quote"):
        assert fk in PROMPT_BUILDERS
        assert callable(get_prompt_builder(fk))
