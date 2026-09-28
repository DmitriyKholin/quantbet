"""
tests/video/test_phase2_regression.py — регресс-тесты ядра Фазы 2 (видео-фабрика).

Цель (Задача 4): закрепить регрессами всё, что доказано живьём, чтобы рефакторинг
рендер-пайплайна в Фазе 3 не сломал СТАРТОВЫЕ форматы (top3/facts/results) и
движок вариативности. Тесты — БЕЗ LLM и БЕЗ БД (dry-путь + чистые функции).

Запуск (в scheduler-контексте, CWD=/app):
    docker compose exec -T scheduler python -m pytest tests/video/ -q

Почему scheduler: script_gen импортирует src.db.database (SessionLocal) на верхнем
уровне — в scheduler окружение БД валидно (доказано живой записью id=1). LLM здесь
НЕ зовётся (проверяем только dry_run=True), токены не тратятся.

ЖЁСТКОЕ ПРАВИЛО тестов: ассерты — ТОЛЬКО на реальное поведение кода, ничего не
придумано. Каждый тест ссылается на функцию/ветку из прод-модуля.
"""
from __future__ import annotations

import pytest

# --- целевые модули (импорт как в проде: пакет src на sys.path=/app) ---
from src.services.video import script_gen
from src.services.video import variety as variety_mod
from src.services.video import hooks as hooks_mod
from src.services.video.prompts import top3, results, facts, get_prompt_builder


# ======================================================================
# 1) _render_hook_text (script_gen.py) — подстановка чисел / фолбэк
# ======================================================================

def _topic_top3_full():
    """Тема режима A с полным первым пиком (как из fetch_top_value_matches)."""
    return {
        "topic_type": "top_value_daily",
        "count": 3,
        "items": [
            {
                "selection_name": "Real Madrid",
                "match_name": "Real Madrid vs Barcelona",
                "available_odd": 1.85,
                "edge_pct": 7.4,
                "our_prob_pct": 61.2,
            },
            {"selection_name": "Inter", "available_odd": 2.1, "edge_pct": 4.0},
        ],
    }


def test_render_hook_substitutes_edge_and_team():
    """{edge}% на {team} -> реальные число+команда из items[0]. Никаких {...}."""
    out = script_gen._render_hook_text("{edge}% value на {team}. Это не случайность.",
                                       _topic_top3_full())
    assert out == "7.4% value на Real Madrid. Это не случайность."
    assert "{" not in out


def test_render_hook_substitutes_odd_and_count_and_number():
    assert script_gen._render_hook_text("Коэффициент {odd}, а реальный шанс выше.",
                                        _topic_top3_full()) == "Коэффициент 1.85, а реальный шанс выше."
    assert script_gen._render_hook_text("{count} матча с перевесом.",
                                        _topic_top3_full()) == "3 матча с перевесом."
    assert script_gen._render_hook_text("Модель даёт {number}% там, где ошибся букмекер.",
                                        _topic_top3_full()) == "Модель даёт 61.2% там, где ошибся букмекер."


def test_render_hook_fallback_when_placeholder_unfilled():
    """Данных нет -> плейсхолдер остаётся -> безопасный фолбэк '' (НЕ сырой {edge})."""
    empty_topic = {"topic_type": "facts_bank", "items": []}
    out = script_gen._render_hook_text("{edge}% value на {team}.", empty_topic)
    assert out == ""


def test_render_hook_partial_data_still_fallbacks():
    """Часть плейсхолдеров заполнима, часть нет -> всё равно фолбэк '' (не оставляем {...})."""
    topic = {"items": [{"selection_name": "Inter"}]}  # есть team, нет edge
    out = script_gen._render_hook_text("{edge}% value на {team}.", topic)
    assert out == ""
    assert "{edge}" not in out


def test_render_hook_empty_input_returns_empty():
    assert script_gen._render_hook_text("", _topic_top3_full()) == ""
    assert script_gen._render_hook_text(None, _topic_top3_full()) == ""


def test_render_hook_no_placeholders_passthrough():
    """Хук без плейсхолдеров возвращается как есть."""
    txt = "Топ-3 матча дня. Третий вас удивит."
    assert script_gen._render_hook_text(txt, _topic_top3_full()) == txt


def test_render_hook_from_results_summary_and_best():
    """number из summary.winrate_pct, odd из best.available_odd (форма fetch_week_results)."""
    topic = {
        "summary": {"winrate_pct": 58.3, "avg_edge_pct": 5.0},
        "best": {"selection_name": "Napoli", "available_odd": 2.35},
    }
    assert script_gen._render_hook_text("Неделя закрыта: {number}% попаданий.",
                                        topic) == "Неделя закрыта: 58.3% попаданий."
    assert script_gen._render_hook_text("Коэффициент {odd} зашёл.",
                                        topic) == "Коэффициент 2.35 зашёл."


# ======================================================================
# 2) top3._fmt_pick — маппинг полей пика (регресс на чинёный баг)
# ======================================================================

def test_top3_fmt_pick_maps_real_fields():
    it = {
        "match_name": "Real Madrid vs Barcelona",
        "selection_name": "Real Madrid",
        "available_odd": 1.85,
        "edge_pct": 7.4,
        "our_prob_pct": 61.2,
        "league_name": "La Liga",
    }
    s = top3._fmt_pick(it)
    assert "Real Madrid vs Barcelona" in s
    assert "La Liga" in s
    assert "Real Madrid" in s          # selection_name как ставка
    assert "1.85" in s                 # коэффициент точь-в-точь
    assert "7.4%" in s                 # edge_pct через _pct_ready (без домножения)
    assert "61.2%" in s                # our_prob_pct через _pct_ready


def test_top3_fmt_pick_soft_missing_fields():
    """Мягкое чтение: минимальный пик не роняет форматтер."""
    s = top3._fmt_pick({"match_name": "A vs B"})
    assert "A vs B" in s
    assert "{" not in s


def test_top3_format_picks_limits_to_three():
    items = [{"match_name": f"M{i}", "available_odd": 1.5 + i} for i in range(5)]
    block = top3._format_picks(items)
    assert "Матч 1" in block and "Матч 3" in block
    assert "Матч 4" not in block       # обрезка до топ-3


def test_top3_format_picks_empty_is_safe():
    assert "нет" in top3._format_picks([]).lower()


# ======================================================================
# 3) _pct vs _pct_ready — краевые случаи (top3 и results)
# ======================================================================

@pytest.mark.parametrize("mod", [top3, results])
def test_pct_ready_never_multiplies(mod):
    """_pct_ready: число УЖЕ в процентах — не домножаем. 0.5 -> '0.5%', 66 -> '66%'."""
    assert mod._pct_ready(0.5) == "0.5%"
    assert mod._pct_ready(66) == "66%"
    assert mod._pct_ready(7.4) == "7.4%"


@pytest.mark.parametrize("mod", [top3, results])
def test_pct_legacy_multiplies_fraction(mod):
    """_pct (legacy): доля 0..1 -> домножаем. 0.5 -> '50%', 0.66 -> '66%', 10 -> '10%'."""
    assert mod._pct(0.5) == "50%"
    assert mod._pct(0.66) == "66%"
    assert mod._pct(10) == "10%"


@pytest.mark.parametrize("mod", [top3, results])
def test_pct_handles_non_numeric(mod):
    assert mod._pct("N/A") == "N/A"
    assert mod._pct_ready(None) == "None"


# ======================================================================
# 4) results._format_metrics + _fmt_best (регресс)
# ======================================================================

def test_results_format_metrics_uses_summary_ready_pcts():
    topic = {
        "summary": {"winrate_pct": 58.3, "roi_pct": 12.5, "total": 12, "hits": 7},
        "best": {"selection_name": "Napoli", "available_odd": 2.35},
    }
    block = results._format_metrics(topic)
    assert "58.3%" in block            # winrate_pct через _pct_ready (НЕ 5830%)
    assert "12.5%" in block            # roi_pct через _pct_ready
    assert "7 из 12" in block
    assert "Napoli" in block and "2.35" in block


def test_results_fmt_best_real_shape():
    best = {"selection_name": "Napoli", "available_odd": 2.35}
    s = results._fmt_best(best)
    assert "Napoli" in s
    assert "2.35" in s


def test_results_format_metrics_empty_is_safe():
    block = results._format_metrics({})
    assert "{" not in block
    assert block.strip() != ""


# ======================================================================
# 5) facts.build — dry-сборка промпта: все 5 ролей + тема
# ======================================================================

def test_facts_build_contains_all_roles_and_theme():
    topic = {"topic": "Что такое value-ставка"}
    variety = {"hook_text": "А знал ли ты?", "structure": "problem_solution"}
    system, user = facts.build(topic, variety, None)
    assert isinstance(system, str) and isinstance(user, str)
    # 5 дефолтных ролей facts
    for role in ("hook", "point_1", "point_2", "takeaway", "outro_cta"):
        assert role in user
    assert "Что такое value-ставка" in user
    assert "А знал ли ты?" in user
    # JSON-контракт вшит в system
    assert "scenes" in system and "bg_keywords" in system


# ======================================================================
# 6) generate_script(dry_run=True) — без LLM/БД, реальные числа в промпте
# ======================================================================

def test_generate_script_dry_run_top3_has_real_numbers():
    """dry_run: собран промпт БЕЗ вызова LLM/БД; реальные числа из темы попали в user."""
    out = script_gen.generate_script(
        "top3", _topic_top3_full(), dry_run=True, seed=42,
    )
    assert out["dry_run"] is True
    assert out["format"] == "top3"
    assert "1.85" in out["user_prompt"]       # коэффициент из данных
    assert "7.4%" in out["user_prompt"]       # edge_pct
    assert "Real Madrid" in out["user_prompt"]
    # variety собран, стиль реальный
    assert out["variety"]["style"] in variety_mod.styles_mod.list_styles()
    # scene_plan прокинут из формата
    assert isinstance(out["scene_plan"], list) and out["scene_plan"]


def test_generate_script_dry_run_results():
    topic = {
        "topic_type": "week_results",
        "summary": {"winrate_pct": 58.3, "roi_pct": 12.5, "total": 12, "hits": 7},
        "best": {"selection_name": "Napoli", "available_odd": 2.35},
    }
    out = script_gen.generate_script("results", topic, dry_run=True, seed=1)
    assert out["dry_run"] is True
    assert "58.3%" in out["user_prompt"]
    assert "Napoli" in out["user_prompt"]


def test_generate_script_dry_run_facts_no_numbers():
    out = script_gen.generate_script(
        "facts", {"topic": "Психология ставок"}, dry_run=True, seed=7,
    )
    assert out["dry_run"] is True
    assert "Психология ставок" in out["user_prompt"]


def test_get_prompt_builder_alive_for_start_formats():
    for fk in ("top3", "results", "facts"):
        assert callable(get_prompt_builder(fk))
    with pytest.raises(KeyError):
        get_prompt_builder("nonexistent_format")


def test_generate_script_unknown_format_raises_early():
    """Неизвестный формат -> ранний честный KeyError (get_format), даже в dry_run."""
    with pytest.raises(KeyError):
        script_gen.generate_script("no_such", {}, dry_run=True)


# ======================================================================
# 7) Антиповтор стилей — build_variety(exclude_style=X) НИКОГДА не вернёт X
# ======================================================================

def test_variety_never_repeats_excluded_style_across_seeds():
    all_styles = variety_mod.styles_mod.list_styles()
    assert len(all_styles) > 1, "нужно >=2 стилей для проверки антиповтора"
    for excl in all_styles:
        for seed in range(120):
            v = variety_mod.build_variety("top3", exclude_style=excl, seed=seed)
            assert v["style"] != excl, (
                f"seed={seed}: вернул исключённый стиль {excl}"
            )


def test_variety_rotates_all_styles():
    """За достаточное число сидов движок использует ВСЕ стили (не залипает на одном)."""
    seen = set()
    for seed in range(200):
        seen.add(variety_mod.build_variety("top3", seed=seed)["style"])
    assert seen == set(variety_mod.styles_mod.list_styles())


def test_variety_is_deterministic_by_seed():
    a = variety_mod.build_variety("top3", seed=123)
    b = variety_mod.build_variety("top3", seed=123)
    assert a == b


# ======================================================================
# 8) Банк хуков — самопроверка (>=20, уникальные id, валидные категории)
#    + has_data=False никогда не даёт хук с needs_data=True
# ======================================================================

def test_hooks_bank_self_validation_passes():
    hooks_mod._validate_bank()  # бросит AssertionError при поломке банка


def test_pick_hook_without_data_never_needs_data():
    """has_data=False -> ТОЛЬКО хуки без плейсхолдеров (защита от сырого {edge})."""
    import random
    for seed in range(60):
        h = hooks_mod.pick_hook("top3", has_data=False, rng=random.Random(seed))
        assert h["needs_data"] is False


def test_variety_self_validation_passes():
    variety_mod._validate()  # согласованность справочников с formats/styles
