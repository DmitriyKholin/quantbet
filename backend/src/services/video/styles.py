"""
services/video/styles.py — Пресеты СТИЛЕЙ faceless-видео (Фаза 2.2).

Стиль = КАК ролик выглядит: шрифт субтитров, палитра, тип xfade-перехода,
оверлеи, интенсивность Ken Burns, раскладка субтитров. Один формат (top3)
можно отрисовать в любом стиле — это ядро вариативности (Часть 4, против
однообразия/теневого бана).

Параметры заданы в терминах, готовых для ffmpeg/libass (Фаза 3):
  - palette.*      — HEX-цвета (#RRGGBB), конверсию в &HBBGGRR для .ass сделает
                     рендер-слой (Фаза 3), здесь держим человекочитаемо.
  - xfade          — transition из набора ffmpeg xfade (fade/slide*/wipe*).
  - kenburns_zoom  — множитель zoompan (1.0 = без зума; 1.15 = мягкий "дыхание").
  - overlays       — список эффектов ffmpeg (vignette/noise), пустой = чистый.
  - subtitle.*     — позиция, размер, караоке-подсветка для .ass.

⚠️ font_file — ПРЕДПОЛАГАЕМЫЙ путь. Реальные пути шрифтов в контейнере ОБЯЗАНЫ
быть сверены через `fc-list` перед Фазой 3. Здесь файл не читается (чистые данные),
поэтому импорт безопасен; валидацию путей делаем на рендер-слое.

Чистые данные + геттеры. Ни БД, ни сети, ни файлов. Импортируется где угодно.
"""
from __future__ import annotations

from typing import Optional

# --- Справочники (для валидации и совместимости с ffmpeg) ---

# Переходы ffmpeg xfade (только реально существующие в ffmpeg 6.1.1).
XFADE_TRANSITIONS = (
    "fade", "fadeblack", "fadewhite",
    "slideleft", "slideright", "slideup", "slidedown",
    "wipeleft", "wiperight", "smoothleft", "circleopen",
)

# Оверлеи-эффекты (ffmpeg-фильтры). Пустой список = без оверлеев.
OVERLAY_EFFECTS = ("vignette", "noise", "grain")

# Позиции субтитров (libass alignment-логика; конкретный \an задаст рендер).
SUBTITLE_POSITIONS = ("center", "bottom", "lower_third")


# --- Пресеты стилей ---
# ВНИМАНИЕ по цветам: HEX #RRGGBB. Рендер-слой (Фаза 3) сам сконвертит в
# .ass-формат &HBBGGRR& при генерации субтитров.
STYLES: dict[str, dict] = {
    "minimal": {
        "key": "minimal",
        "title": "Минимализм",
        # Логическое имя шрифта + предполагаемый путь (СВЕРИТЬ fc-list перед Фазой 3).
        "font_name": "DejaVu Sans",
        "font_file": "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "palette": {
            "bg": "#0E0E12",
            "primary": "#FFFFFF",
            "accent": "#4DA3FF",
            "text": "#FFFFFF",
            "outline": "#000000",
        },
        "xfade": "fade",
        "kenburns_zoom": 1.08,      # очень мягко
        # xfade_dur — длительность кросс-перехода между сценами (сек).
        # kenburns_dirs — направления движения камеры; compose берёт
        # их по индексу сцены, чтобы соседние сцены двигались по-разному.
        "xfade_dur": 0.55,   # 0.30 математически работал (31.98->30.50с),
        # но на глаз неотличим от резкой склейки — просмотр job 31
        # показал «переходов нет». 0.55с уже читается как переход,
        # но ещё не тормозит динамику вертикального ролика.
        "kenburns_dirs": ["in_center", "out_center", "pan_right", "pan_left"],
        "overlays": [],             # чисто, без шума
        "subtitle": {
            "position": "center",
            "font_size": 64,
            "karaoke_highlight": "#3B82F6",
            "outline_px": 3,
        },
    },
    "neon": {
        "key": "neon",
        "title": "Неон",
        "font_name": "DejaVu Sans Bold",
        "font_file": "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "palette": {
            "bg": "#0A0016",
            "primary": "#00F0FF",
            "accent": "#FF2E97",
            "text": "#FFFFFF",
            "outline": "#12002A",
        },
        "xfade": "smoothleft",
        "kenburns_zoom": 1.15,
        "xfade_dur": 0.55,   # 0.30 математически работал (31.98->30.50с),
        # но на глаз неотличим от резкой склейки — просмотр job 31
        # показал «переходов нет». 0.55с уже читается как переход,
        # но ещё не тормозит динамику вертикального ролика.
        "kenburns_dirs": ["in_center", "out_center", "pan_right", "pan_left"],
        "overlays": ["vignette"],
        "subtitle": {
            "position": "center",
            "font_size": 68,
            "karaoke_highlight": "#3B82F6",
            "outline_px": 4,
        },
    },
    "sport": {
        "key": "sport",
        "title": "Спорт",
        "font_name": "Liberation Sans Bold",
        "font_file": "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",  # системный (fc-list 2026-08-18)
        "palette": {
            "bg": "#06121F",
            "primary": "#00E676",
            "accent": "#FFC400",
            "text": "#FFFFFF",
            "outline": "#001018",
        },
        "xfade": "slideleft",
        "kenburns_zoom": 1.18,      # динамичнее
        "xfade_dur": 0.55,   # 0.30 математически работал (31.98->30.50с),
        # но на глаз неотличим от резкой склейки — просмотр job 31
        # показал «переходов нет». 0.55с уже читается как переход,
        # но ещё не тормозит динамику вертикального ролика.
        "kenburns_dirs": ["in_center", "out_center", "pan_right", "pan_left"],
        "overlays": ["vignette"],
        "subtitle": {
            "position": "bottom",
            "font_size": 66,
            "karaoke_highlight": "#3B82F6",
            "outline_px": 4,
        },
    },
    "cinema": {
        "key": "cinema",
        "title": "Кино",
        "font_name": "Noto Serif",
        "font_file": "/usr/share/fonts/truetype/noto/NotoSerif-Bold.ttf",  # системный (fc-list 2026-08-18)
        "palette": {
            "bg": "#000000",
            "primary": "#EDE6D6",
            "accent": "#C9A227",
            "text": "#F5F0E6",
            "outline": "#000000",
        },
        "xfade": "fadeblack",
        "kenburns_zoom": 1.12,
        "xfade_dur": 0.55,   # 0.30 математически работал (31.98->30.50с),
        # но на глаз неотличим от резкой склейки — просмотр job 31
        # показал «переходов нет». 0.55с уже читается как переход,
        # но ещё не тормозит динамику вертикального ролика.
        "kenburns_dirs": ["in_center", "out_center", "pan_right", "pan_left"],
        "overlays": ["vignette", "grain"],
        "subtitle": {
            "position": "lower_third",
            "font_size": 58,
            "karaoke_highlight": "#3B82F6",
            "outline_px": 2,
        },
    },
}

# Фирменный синий QuantBet (совпадает с blue-500 фронта, #3B82F6).
# Подсветка караоке едина для всех стилей: цвет бренда должен читаться
# одинаково во всех роликах — это часть узнаваемости, а не декор стиля.
BRAND_BLUE = "#3B82F6"

ALL_STYLES = tuple(STYLES.keys())


def get_style(key: str) -> dict:
    """Пресет стиля по ключу. KeyError с внятным текстом, если нет такого."""
    if key not in STYLES:
        raise KeyError(
            f"Неизвестный стиль '{key}'. Доступны: {sorted(STYLES.keys())}"
        )
    return dict(STYLES[key])


def list_styles() -> list[str]:
    """Все ключи стилей (отсортированы)."""
    return sorted(STYLES.keys())


def _is_hex_color(v: str) -> bool:
    return isinstance(v, str) and len(v) == 7 and v[0] == "#" and all(
        c in "0123456789abcdefABCDEF" for c in v[1:]
    )


def _validate_presets() -> None:
    """
    Самопроверка целостности стилей (опечатки в справочных значениях, цвета).
    НЕ проверяет существование font_file на диске — это делает рендер-слой
    (Фаза 3) через fc-list, чтобы этот модуль оставался чистым (без I/O).
    """
    for key, s in STYLES.items():
        assert s["key"] == key, f"key-рассинхрон в стиле {key}"
        assert s["xfade"] in XFADE_TRANSITIONS, f"{key}: bad xfade {s['xfade']}"
        for eff in s["overlays"]:
            assert eff in OVERLAY_EFFECTS, f"{key}: bad overlay {eff}"
        assert 1.0 <= s["kenburns_zoom"] <= 1.5, f"{key}: kenburns_zoom вне [1.0,1.5]"
        pal = s["palette"]
        for ck in ("bg", "primary", "accent", "text", "outline"):
            assert ck in pal and _is_hex_color(pal[ck]), f"{key}: bad palette.{ck}"
        sub = s["subtitle"]
        assert sub["position"] in SUBTITLE_POSITIONS, f"{key}: bad subtitle.position"
        assert isinstance(sub["font_size"], int) and 30 <= sub["font_size"] <= 120, \
            f"{key}: bad font_size"
        assert _is_hex_color(sub["karaoke_highlight"]), f"{key}: bad karaoke_highlight"
        assert isinstance(s["font_file"], str) and s["font_file"].endswith((".ttf", ".otf")), \
            f"{key}: bad font_file ext"
