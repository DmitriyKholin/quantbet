"""
services/video/variety.py — Движок ВАРИАТИВНОСТИ, Фаза 2.6b.

Собирает случайную комбинацию для одного ролика:
  стиль + голос + хук + музыка + структура
под заданный формат. Главное требование (Часть 4, анти-теневой-бан):
НЕ повторять СТИЛЬ два раза подряд.

Архитектура — STATELESS: last_style приходит аргументом (exclude_style).
Модуль НЕ трогает БД. Кто хранит last_style (job/строка/файл) — решается на
уровне интеграции (Фаза 6). Это делает движок чисто тестируемым (rng=seed).

Границы ответственности:
  - variety берёт СТИЛИ из styles.py, ХУК из hooks.py, а голоса/музыку/
    структуры — из локальных справочников этого модуля.
  - voice_profile формата (formats.py) уважается как БАЗА; конкретный voice_id
    варьируется внутри профиля (разнообразие тембров одного типа).

⚠️ voice_id и music_mood — пока ЛОГИЧЕСКИЕ КЛЮЧИ-ЗАГЛУШКИ (без привязки к
реальным TTS-голосам/mp3). Реальные ассеты подключаются в Фазе 4 (TTS) и
Фазе 3 (музыка). Здесь фиксируется КОНТРАКТ выбора, не файлы.

Чистые данные + геттеры + rng. Ни БД, ни сети, ни файлов, ни LLM.
"""
from __future__ import annotations

import random
from typing import Optional

from src.services.video import styles as styles_mod
from src.services.video import hooks as hooks_mod
from src.services.video.formats import get_format

# --- Справочники вариативности ---

# Голоса-заглушки, сгруппированы по voice_profile из formats.py.
# В Фазе 4 значения заменятся реальными TTS voice_id (структуру сохраняем).
VOICES_BY_PROFILE: dict[str, tuple[str, ...]] = {
    "confident": ("voice_confident_a", "voice_confident_b"),
    "calm":      ("voice_calm_a", "voice_calm_b"),
    "energetic": ("voice_energetic_a", "voice_energetic_b"),
    "emotional": ("voice_emotional_a",),
    "deep":      ("voice_deep_a",),
}

# Настроение музыки-заглушки (реальные треки — Фаза 3).
MUSIC_MOODS = ("uplifting", "tension", "calm_ambient", "epic", "energetic_beat")

# Рекомендованная музыка под формат (мягкая привязка настроения к типу ролика).
FORMAT_MUSIC: dict[str, tuple[str, ...]] = {
    "top3": ("energetic_beat", "tension", "uplifting"),
    "results": ("epic", "uplifting"),
    "facts": ("calm_ambient", "uplifting"),
    "reaction": ("tension", "energetic_beat"),
    "quote": ("calm_ambient", "epic"),
    "news_take": ("energetic_beat", "tension"),
}

# Варианты структуры повествования (лёгкая вариация внутри формата).
# script_gen (2.4) использует как подсказку компоновки, поверх scene_plan формата.
STRUCTURE_VARIANTS: dict[str, tuple[str, ...]] = {
    "top3": ("countdown_3_2_1", "best_first", "build_up"),
    "results": ("recap_metrics", "hero_first"),
    "facts": ("problem_solution", "myth_bust"),
    "reaction": ("fact_result", "result_fact"),
    "quote": ("quote",),
    "news_take": ("news_angle", "question_answer"),
}


def _pick(seq, rng: random.Random):
    return rng.choice(list(seq))


def build_variety(
    format_key: str,
    exclude_style: Optional[str] = None,
    exclude_hook_ids: Optional[set[str]] = None,
    has_data: bool = True,
    seed: Optional[int] = None,
) -> dict:
    """
    Собирает комбинацию под формат.

    format_key       — ключ из formats.py (top3/facts/...).
    exclude_style    — last_style: НЕ выбираем его (анти-повтор 2 подряд).
    exclude_hook_ids — недавно использованные хуки (антиповтор).
    has_data         — есть ли данные формата (влияет на выбор хука).
    seed             — для детерминизма в тестах.

    Возвращает dict: format, style, voice_profile, voice_id, hook, music_mood,
    structure. Всё — из реальных справочников, ничего не выдумывается.
    """
    rng = random.Random(seed)
    fmt = get_format(format_key)  # бросит KeyError на неизвестный формат

    # --- СТИЛЬ: из styles.py, исключая last_style (если это не опустошит пул) ---
    all_styles = styles_mod.list_styles()
    style_pool = all_styles
    if exclude_style and exclude_style in all_styles and len(all_styles) > 1:
        style_pool = [s for s in all_styles if s != exclude_style]
    style_key = _pick(style_pool, rng)

    # --- ГОЛОС: базовый профиль из формата, конкретный id варьируем ---
    voice_profile = fmt["voice_profile"]
    voice_pool = VOICES_BY_PROFILE.get(voice_profile) or ("voice_default",)
    voice_id = _pick(voice_pool, rng)

    # --- ХУК: делегируем в hooks.py (учитывает has_data + антиповтор) ---
    hook = hooks_mod.pick_hook(
        format_key,
        has_data=has_data,
        exclude_ids=exclude_hook_ids,
        rng=rng,
    )

    # --- МУЗЫКА: настроение под формат (или любое из общего набора) ---
    music_pool = FORMAT_MUSIC.get(format_key) or MUSIC_MOODS
    music_mood = _pick(music_pool, rng)

    # --- СТРУКТУРА: вариант под формат (или дефолт из самого формата) ---
    struct_pool = STRUCTURE_VARIANTS.get(format_key) or (fmt["structure"],)
    structure = _pick(struct_pool, rng)

    return {
        "format": format_key,
        "style": style_key,
        "voice_profile": voice_profile,
        "voice_id": voice_id,
        "hook_id": hook["id"],
        "hook_text": hook["text"],
        "hook_needs_data": hook["needs_data"],
        "music_mood": music_mood,
        "structure": structure,
    }


def _validate() -> None:
    """Самопроверка справочников на согласованность с formats/styles."""
    from src.services.video.formats import FORMATS, VOICE_PROFILES
    # Каждый voice_profile формата должен иметь голоса.
    for fk, f in FORMATS.items():
        vp = f["voice_profile"]
        assert vp in VOICES_BY_PROFILE, f"нет голосов для профиля {vp} (формат {fk})"
    # Профили в VOICES_BY_PROFILE — валидные.
    for vp in VOICES_BY_PROFILE:
        assert vp in VOICE_PROFILES, f"неизвестный voice_profile {vp}"
    # Музыкальные настроения валидны.
    for fk, moods in FORMAT_MUSIC.items():
        assert fk in FORMATS, f"FORMAT_MUSIC ссылается на неизвестный формат {fk}"
        for m in moods:
            assert m in MUSIC_MOODS, f"{fk}: bad music_mood {m}"
    # Структуры покрывают форматы.
    for fk in STRUCTURE_VARIANTS:
        assert fk in FORMATS, f"STRUCTURE_VARIANTS: неизвестный формат {fk}"
