"""
services/video/compose.py — ffmpeg-сборка ролика (Фаза 6.1/6.2/6.3).

Чистые функции. Ни БД, ни сети, ни нашего API. На вход — готовые артефакты
пайплайна (аудио сцен, фоны, .ass субтитры, пресет стиля), на выход — .mp4
1080x1920 H.264 yuv420p, пригодный для Instagram/YouTube Shorts.

СТРАТЕГИЯ (первый прод-baseline — синхрон важнее косметики):
  ФАЗА A: каждая сцена -> нормализованный клип scene_i.mp4 (1080x1920, 30fps,
          yuv420p, длительность = duration_sec). Видео (pexels_video/generated)
          -> scale+crop; фото (pexels_photo/pixabay_photo) -> zoompan (Ken Burns).
  ФАЗА B: склейка клипов ВСТЫК (concat) -> микс аудио сцен по start_offset_sec
          (adelay+amix) -> burn-in .ass -> overlays (vignette/grain) -> финал.

ПОЧЕМУ concat, а не xfade (осознанно):
  Тайминг сабов/аудио задан абсолютно (start_offset_sec, off[i]=Σdur). concat
  встык совпадает с ним ПОБИТОВО -> нулевой дрейф. xfade укорачивает таймлайн
  на длительность перехода -> дрейф сабов к концу ролика. xfade добавим ОТДЕЛЬНЫМ
  шагом с честным пересчётом оффсетов. style['xfade'] сохраняем как параметр.

БЕЗОПАСНОСТЬ СОСЕДЕЙ (TrendGen/fcwr):
  каждый ffmpeg — nice -n 10 + -threads 2 + timeout. Короткие процессы вместо
  одного мега-графа: битую сцену видно на её клипе, граф не зависает.

ПУТИ: приходят относительными от корня проекта (cwd scheduler=/opt/quantbet).
Резолвим через _abspath -> надёжно независимо от cwd вызывающего.

Факты окружения (разведка 20260819): ffmpeg 7.1.5, фильтры zoompan/xfade/
subtitles/vignette/noise/scale/crop/overlay/amix/adelay/drawtext — все OK.
Шрифты dejavu/liberation/noto — на местах. nice -> /usr/bin/nice. nproc=6.
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Optional

logger = logging.getLogger(__name__)


class ComposeError(RuntimeError):
    """
    Доменная ошибка сборки видео: ffmpeg вернул ненулевой код, входной файл
    отсутствует или истёк таймаут.

    Отдельный тип нужен, чтобы render_job_service отличал ожидаемый сбой
    сборки (job -> failed с текстом причины) от инфраструктурного падения,
    которое должно уйти наверх и не маскироваться под «видео не собралось».
    """


@dataclass
class ComposeResult:
    """
    Результат сборки финального видео.

    Возвращается из render_video и разбирается в render_job_service:
    output_path идёт в job.output_path, остальное — в лог и ответ API.
    width/height/pix_fmt/has_audio уже провалидированы через ffprobe
    (1080x1920, yuv420p, аудио есть) — здесь это факты о готовом файле,
    а не пожелания.
    """
    output_path: str
    duration_sec: float
    width: int
    height: int
    pix_fmt: str
    has_audio: bool
    scene_count: int
    meta: dict = field(default_factory=dict)

# --- Целевая геометрия/формат (вертикаль под Reels/Shorts) ---
TARGET_W = 1080
TARGET_H = 1920
FPS = 30

# --- Классификация фонов (значения kind из backgrounds.py) ---
_VIDEO_KINDS = ("pexels_video", "generated")           # готовые .mp4 -> scale+crop
# commons_photo — фото персоны с Wikimedia Commons (backgrounds, приоритет №0).
# КРИТИЧНО перечислить здесь: иначе normalize_scene_clip уходит в ветку
# «неизвестный kind -> video» и пытается читать JPG со -stream_loop.
# Ken Burns на портретном фото — как раз нужное поведение.
_PHOTO_KINDS = ("pexels_photo", "pixabay_photo", "commons_photo")       # .jpg -> zoompan (Ken Burns)

# --- Щадящие лимиты ffmpeg (не душим соседей) ---
_NICE = ["nice", "-n", "10"]
_THREADS = ["-threads", "2"]

# --- Таймауты (сек) ---
_CLIP_TIMEOUT = 420            # нормализация одной сцены (zoompan на видео тяжелее)
_FINAL_TIMEOUT = 600           # финальная склейка+кодирование всего ролика
_PROBE_TIMEOUT = 30

# --- Кодек финала ---
_X264_PRESET = "medium"        # баланс качество/скорость для 6 ядер
_X264_CRF = "23"               # соцсети сами пережмут; 23 = визуально чисто
_AUDIO_BITRATE = "160k"

# overlay-ключ стиля -> ffmpeg-фильтр (grain у нас = noise)
_OVERLAY_FILTER = {
    "vignette": "vignette",
    "noise": "noise=alls=8:allf=t",
    "grain": "noise=alls=10:allf=t+u",
}


# --- CTA-карточка (финальный кадр) ---
# Больше половины Reels смотрят БЕЗ ЗВУКА: призыв, который только звучит,
# для этой аудитории не существует. Карточка делает его видимым.
_CTA_DURATION = 1.5
_CTA_LOGO_PATH = "uploads/branding/watermark.png"
_CTA_LOGO_W = 300
_CTA_BG = "0x0B0F14"
_CTA_ACCENT = "0x3B82F6"
_CTA_BRAND = "QUANTBET"
_CTA_SITE = "quantbet.ru"
_CTA_TAGLINE = "МАТЕМАТИКА ВМЕСТО ИНТУИЦИИ"

# Анимация: длительность въезда элементов и push-in фона
_ANIM_IN = 0.45          # сек, слайд/фейд появления плашек и гербов
_PUSH_ZOOM = 1.10        # во сколько раз наезжает видео-фон за сцену
_MATCH_HIDE_AT = 5.0     # сек, когда прячем плашку матча (смена картинки в кадре)
_PICK_SHOW_AT = 0.9      # сек, когда выезжает плашка прогноза


# ============================================================
# INTRO-ОВЕРЛЕЙ: крупный текст хука на первые 0.9с ролика.
#
# ЗАЧЕМ: решение «смотреть или свайпнуть» зритель принимает за первые
# секунды, и значительная часть просмотров начинается БЕЗ ЗВУКА. Ролик,
# который в первую секунду не сообщает ничего глазу, проигрывает
# независимо от качества озвучки и текста.
#
# ПОЧЕМУ ОВЕРЛЕЙ, А НЕ ОТДЕЛЬНЫЙ КЛИП: отдельный клип удлинил бы
# таймлайн и сдвинул ВСЕ оффсеты аудио и субтитров. Оверлей живёт
# внутри сцены 0 — тайминги не двигаются ни на кадр.
#
# ПРО \N: в drawtext перенос строки это \N. В Python это начало
# escape \N{...}, поэтому строки с ним — raw.
# ============================================================
_INTRO_DURATION = 0.9      # сек видимости
_INTRO_FONT_SIZE = 86
_INTRO_FADE_IN = 0.10
_INTRO_FADE_OUT = 0.20
_INTRO_MAX_LINE = 18       # символов в строке при fontsize 86
_INTRO_MAX_CHARS = 58      # длиннее за 0.9с не прочитать


def _wrap_intro_text(text: str) -> str:
    r"""Перенос по словам, разделитель \N (drawtext сам не переносит)."""
    words = (text or "").split()
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > _INTRO_MAX_LINE:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    return r"\N".join(lines[:3])          # максимум 3 строки


def _intro_drawtext(text: str, style: dict, txt_path: str) -> str:
    r"""
    drawtext-фильтр интро (первые _INTRO_DURATION секунд сцены 0).
    Пустой текст -> "" (вызывающий пропускает оверлей).

    ТЕКСТ ИДЁТ ЧЕРЕЗ ФАЙЛ, НЕ ЧЕРЕЗ text=.
    drawtext трактует '%' как начало подстановки %{...}; экранирование \%
    снимается парсером фильтрографа, и фильтр падает со "Stray %", молча
    не нарисовав НИЧЕГО (rc=0). У нас проценты в каждом втором хуке, так
    что это не краевой случай, а основной. textfile= + expansion=none
    снимает вопрос целиком: ни %, ни ':', ни переносы экранировать не надо.

    txt_path — куда положить текст (рядом с клипом сцены). Файл переживает
    только один запуск ffmpeg; чистится вместе с папкой job.
    """
    t = (text or "").strip()
    if not t:
        return ""
    if len(t) > _INTRO_MAX_CHARS:
        t = t[:_INTRO_MAX_CHARS].rsplit(" ", 1)[0]

    # перенос по словам: drawtext сам не переносит
    words, lines, cur = t.split(), [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > _INTRO_MAX_LINE:
            lines.append(" ".join(cur))
            cur = [w]
        else:
            cur.append(w)
    if cur:
        lines.append(" ".join(cur))
    lines = lines[:3]

    _ensure_dir(os.path.dirname(os.path.abspath(txt_path)))
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    fi, fo = _INTRO_FADE_IN, _INTRO_FADE_OUT
    hold = max(0.1, _INTRO_DURATION - fi - fo)
    off = fi + hold
    alpha = (f"if(lt(t,{fi}),t/{fi},"
             f"if(lt(t,{off:.2f}),1,"
             f"max(0,1-(t-{off:.2f})/{fo})))")
    return (
        f"drawtext=fontfile={_OVERLAY_FONT}:"
        f"textfile='{_ass_escape_path(os.path.abspath(txt_path))}':"
        f"expansion=none:"
        f"x=(w-tw)/2:y=(h-th)/2-120:"
        f"fontsize={_INTRO_FONT_SIZE}:fontcolor=white:"
        f"line_spacing=14:borderw=5:bordercolor=black@0.9:"
        f"box=1:boxcolor=black@0.5:boxborderw=26:"
        f"alpha='{alpha}':enable='lt(t,{_INTRO_DURATION})'"
    )

def _project_root() -> str:
    """
    Корень проекта = /opt/quantbet (cwd scheduler). Пути в манифестах —
    относительные от него. Берём cwd процесса; если запущено из иного места,
    относительные пути всё равно валидны при cwd=/opt/quantbet (штатный кейс).
    """
    return os.getcwd()


def _abspath(path: str) -> str:
    """Абсолютный путь: как есть если абсолютный, иначе от корня проекта."""
    if not path:
        raise ComposeError("пустой путь")
    if os.path.isabs(path):
        return path
    return os.path.abspath(os.path.join(_project_root(), path))


def _ensure_dir(path: str) -> None:
    os.makedirs(os.path.abspath(path), exist_ok=True)


def _valid_file(path: str, min_bytes: int = 1024) -> bool:
    return os.path.exists(path) and os.path.getsize(path) >= min_bytes


def _run_ffmpeg(cmd: list, timeout: int, what: str) -> None:
    """Запуск ffmpeg с nice, захватом stderr, таймаутом. Бросает ComposeError."""
    full = _NICE + cmd
    logger.debug("compose: %s :: %s", what, " ".join(full))
    try:
        subprocess.run(full, capture_output=True, text=True, timeout=timeout, check=True)
    except subprocess.CalledProcessError as e:
        tail = (e.stderr or "")[-1500:]
        raise ComposeError(f"{what} failed (rc={e.returncode}): {tail}") from e
    except subprocess.TimeoutExpired as e:
        raise ComposeError(f"{what} timeout {timeout}s") from e
    except FileNotFoundError as e:
        raise ComposeError(f"{what}: ffmpeg/nice не найден: {e}") from e


def ffprobe(path: str) -> dict:
    """
    Читает поток файла: width/height/pix_fmt/duration/has_audio. Read-only.
    Используется для ВАЛИДАЦИИ финала (не «файл есть», а «поток валиден»).
    """
    ap = _abspath(path)
    if not _valid_file(ap):
        raise ComposeError(f"ffprobe: файл пуст/нет: {ap}")
    cmd = [
        "ffprobe", "-hide_banner", "-loglevel", "error",
        "-show_streams", "-show_format", "-of", "json", ap,
    ]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=_PROBE_TIMEOUT, check=True)
        data = json.loads(r.stdout or "{}")
    except subprocess.CalledProcessError as e:
        raise ComposeError(f"ffprobe rc={e.returncode}: {(e.stderr or '')[-500:]}") from e
    except (subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        raise ComposeError(f"ffprobe failed: {e}") from e

    v = next((s for s in data.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in data.get("streams", []) if s.get("codec_type") == "audio"), None)
    if v is None:
        raise ComposeError(f"ffprobe: нет видео-потока в {ap}")
    dur = 0.0
    try:
        dur = float(data.get("format", {}).get("duration") or v.get("duration") or 0.0)
    except (TypeError, ValueError):
        dur = 0.0
    return {
        "width": int(v.get("width") or 0),
        "height": int(v.get("height") or 0),
        "pix_fmt": v.get("pix_fmt") or "",
        "duration": dur,
        "has_audio": a is not None,
    }


def _ass_escape_path(path: str) -> str:
    """
    Экранирование пути для фильтра subtitles= (libass). Спецсимволы : ' \\
    ломают парсер filtergraph. Абсолютный путь без спецсимволов у нас штатно,
    но экранируем на всякий (двоеточие -> \\:, бэкслеш, апостроф).
    """
    p = path.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    return p


# =====================================================================
# ФАЗА A: нормализация одной сцены -> клип 1080x1920/30fps/yuv420p
# =====================================================================
def _normalize_video_scene(src: str, dur: float, out: str,
                           overlay_ctx: dict = None, style: dict = None,
                           intro_text: str = None) -> None:
    """
    Видео-фон (pexels_video/generated) -> клип точной длительности.
    scale чтобы ПОКРЫТЬ кадр (увеличиваем по большей стороне) -> crop по центру.
    Зацикливаем короткий футаж (-stream_loop -1) и режем по -t dur.
    Убираем исходное аудио фона (звук = только наша озвучка, монтируется в Фазе B).
    """
    # Медленный наезд (push-in). Раньше видео-фон после crop был статичен —
    # в кадре не двигалось НИЧЕГО, и зритель уходил. Масштабируем с запасом,
    # чтобы зум не оголил края, затем zoompan с d=1 (кадр-в-кадр для видео).
    up_w, up_h = int(TARGET_W * 1.25), int(TARGET_H * 1.25)
    frames = max(1, int(round(dur * FPS)))
    step = (_PUSH_ZOOM - 1.0) / frames
    vf = (
        f"scale={up_w}:{up_h}:force_original_aspect_ratio=increase,"
        f"crop={up_w}:{up_h},"
        f"fps={FPS},"
        f"zoompan=z='min(zoom+{step:.6f},{_PUSH_ZOOM})':"
        f"x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
        f"d=1:s={TARGET_W}x{TARGET_H}:fps={FPS},"
        f"setsar=1,scale=out_range=tv,format=yuv420p"
    )
    # Intro-оверлей дописываем в конец vf: он должен лечь ПОВЕРХ
    # картинки, но под плашками матча (те рисуются в filter_complex).
    _intro_f = _intro_drawtext(intro_text, style or {}, out + ".intro.txt")
    if _intro_f:
        vf = vf + "," + _intro_f

    extra_inputs, ov_parts, out_label = _build_scene_overlay(
        overlay_ctx, style or {}, "base", input_offset=1, dur=dur,
        txt_prefix=out
    ) if overlay_ctx else ([], [], None)

    if ov_parts:
        # -vf-цепочку переносим в filter_complex как [0:v]...[base], поверх — оверлей
        fc = f"[0:v]{vf}[base];" + ";".join(ov_parts)
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *_THREADS,
            "-stream_loop", "-1", "-i", src,
            *extra_inputs,
            "-t", f"{dur:.3f}",
            "-an",
            "-filter_complex", fc,
            "-map", f"[{out_label}]",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            out,
        ]
    else:
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *_THREADS,
            "-stream_loop", "-1", "-i", src,
            "-t", f"{dur:.3f}",
            "-an",
            "-vf", vf,
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            out,
        ]
    _run_ffmpeg(cmd, _CLIP_TIMEOUT, f"normalize_video_scene({os.path.basename(src)})")


# Направления Ken Burns. Даём каждой сцене своё движение,
# иначе зум-инward на каждой сцене подряд выглядит однообразно.
# Индекс сцены % 4 -> направление.
_KB_DIRS = ("in_center", "out_center", "pan_right", "pan_left")


def _normalize_photo_scene(src: str, dur: float, out: str, zoom: float,
                           overlay_ctx: dict = None, style: dict = None,
                           direction: str = "in_center",
                           intro_text: str = None) -> None:
    """
    Фото-фон (pexels_photo/pixabay_photo) -> клип с Ken Burns (zoompan).
    Плавный зум от 1.0 до `zoom` за длительность сцены. Кадрируем под 1080x1920.

    zoompan тонкость: работает по кадрам. d = dur*FPS кадров. Предварительно
    масштабируем фото С ЗАПАСОМ (крупнее кадра), чтобы зум не оголил края.
    """
    frames = max(1, int(round(dur * FPS)))
    # запас под зум: увеличиваем базу, чтобы при z<=zoom не было чёрных полей
    upscale_w = int(TARGET_W * 1.5)
    upscale_h = int(TARGET_H * 1.5)
    zmax = max(1.01, float(zoom))
    # Движение зависит от direction. Одинаковый зум-in на каждой сцене
    # подряд читается как слайд-шоу; чередование даёт ощущение монтажа.
    _step = (zmax - 1.0) / frames
    if direction == "out_center":
        # Отъезд: стартуем на zmax и уходим к 1.0
        _z_expr = f"if(eq(on,1),{zmax:.4f},max(1.0,zoom-{_step:.6f}))"
    else:
        _z_expr = f"min(zoom+{_step:.6f},{zmax:.4f})"

    if direction == "pan_right":
        _x_expr = "iw/2-(iw/zoom/2)+on*0.4"
    elif direction == "pan_left":
        _x_expr = "iw/2-(iw/zoom/2)-on*0.4"
    else:
        _x_expr = "iw/2-(iw/zoom/2)"

    vf = (
        f"scale={upscale_w}:{upscale_h}:force_original_aspect_ratio=increase,"
        f"crop={upscale_w}:{upscale_h},"
        f"zoompan=z='{_z_expr}':"
        f"x='{_x_expr}':y='ih/2-(ih/zoom/2)':"
        f"d={frames}:s={TARGET_W}x{TARGET_H}:fps={FPS},"
        f"setsar=1,scale=out_range=tv,format=yuv420p"
    )
    _intro_f = _intro_drawtext(intro_text, style or {}, out + ".intro.txt")
    if _intro_f:
        vf = vf + "," + _intro_f

    extra_inputs, ov_parts, out_label = _build_scene_overlay(
        overlay_ctx, style or {}, "base", input_offset=1, dur=dur,
        txt_prefix=out
    ) if overlay_ctx else ([], [], None)

    if ov_parts:
        fc = f"[0:v]{vf}[base];" + ";".join(ov_parts)
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *_THREADS,
            "-loop", "1", "-i", src,
            *extra_inputs,
            "-t", f"{dur:.3f}",
            "-an",
            "-filter_complex", fc,
            "-map", f"[{out_label}]",
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            out,
        ]
    else:
        cmd = [
            "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
            *_THREADS,
            "-loop", "1", "-i", src,
            "-t", f"{dur:.3f}",
            "-an",
            "-vf", vf,
            "-r", str(FPS),
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-pix_fmt", "yuv420p",
            out,
        ]
    _run_ffmpeg(cmd, _CLIP_TIMEOUT, f"normalize_photo_scene({os.path.basename(src)})")


def normalize_scene_clip(bg_kind: str, bg_path: str, dur: float, out: str,
                         kenburns_zoom: float,
                         scene_index: int = 0,
                         overlay_ctx: dict = None, style: dict = None,
                         intro_text: str = None) -> None:
    """
    Диспетчер нормализации сцены по типу фона. Готовый клип -> out.
    Видео: scale+crop. Фото: zoompan(Ken Burns).
    """
    src = _abspath(bg_path)
    if not _valid_file(src):
        raise ComposeError(f"фон сцены не найден: {src}")
    _ensure_dir(os.path.dirname(os.path.abspath(out)))
    if bg_kind in _VIDEO_KINDS:
        _normalize_video_scene(src, dur, out, overlay_ctx, style, intro_text)
    elif bg_kind in _PHOTO_KINDS:
        _kb_dir = _KB_DIRS[scene_index % len(_KB_DIRS)]
        _normalize_photo_scene(src, dur, out, kenburns_zoom, overlay_ctx, style,
                               direction=_kb_dir, intro_text=intro_text)
    else:
        # неизвестный kind -> трактуем как видео (безопаснее: без зума)
        logger.warning("compose: неизвестный bg_kind=%r -> video-ветка", bg_kind)
        _normalize_video_scene(src, dur, out, overlay_ctx, style, intro_text)
    if not _valid_file(out):
        raise ComposeError(f"нормализация дала пустой клип: {out}")


# =====================================================================
# ФАЗА B: склейка + аудио + субтитры + overlays + финал
# =====================================================================
# --- Watermark (брендовый логотип, один на все стили) ---
# Graceful: файла нет -> overlay пропускается, ролик как раньше.
_WATERMARK_PATH = "uploads/branding/watermark.png"
_WATERMARK_WIDTH = 120          # ширина лого в кадре (px)
_WATERMARK_MARGIN = 40          # отступ от краёв (px)

# ============================================================
# Оверлей матча на КЛИПЕ СЦЕНЫ (гербы + плашки). Профессиональная раскладка.
# Рисуется в Фазе A (нормализация сцены), НЕ в финале -> аудио/сабы нетронуты.
# ============================================================
from src.services.video.bg_assets import get_match_logos  # noqa: E402

# Шрифт плашек: DejaVuSans-Bold — кириллица+латиница (разведка 20260821: на месте).
_OVERLAY_FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
_LOGO_W = 130            # ширина герба в кадре (px)
_LOGO_MARGIN_X = 70      # отступ гербов от боковых краёв
_LOGO_Y = 235            # верхняя позиция гербов (ниже watermark-зоны сервиса)
_MATCH_Y = 400           # y плашки матча (сохраняет отступ под гербами)
_PICK_Y_FROM_BOTTOM = 470  # плашка прогноза: h - это (над зоной субтитров)
_MATCH_FONTSIZE = 50
_PICK_FONTSIZE = 46


def _escape_drawtext(text: str) -> str:
    r"""
    Экранирование текста для drawtext. Критично: '%' -> '\%' (Stray %),
    ':' -> '\:', "'" -> "\'", '\' -> '\\'. По факту теста 20260821.
    """
    if text is None:
        return ""
    t = str(text)
    t = t.replace("\\", "\\\\")
    t = t.replace("%", "\\%")
    t = t.replace(":", "\\:")
    t = t.replace("'", "\\'")
    return t


def _accent_color(style: dict) -> str:
    """accent-цвет стиля -> 0xRRGGBB для ffmpeg (плашка прогноза)."""
    hexc = ((style or {}).get("palette", {}) or {}).get("accent", "#FFD700")
    h = str(hexc).lstrip("#")
    if len(h) != 6:
        h = "FFD700"
    return f"0x{h.upper()}"


def _overlay_texts(ctx: dict) -> tuple[str, str]:
    """
    Из match_ctx -> (строка матча, строка прогноза). Латиница (по решению).
      матч:    'ATHLETIC CLUB — SEVILLA FC'
      прогноз: 'П2 · 5.07 · edge +13%'  (кириллица рынка ок, шрифт тянет)
    """
    home = (ctx.get("home") or "").upper()
    away = (ctx.get("away") or "").upper()
    match_line = f"{home} — {away}" if home and away else (home or away or "")

    parts = []
    if ctx.get("selection"):
        parts.append(str(ctx["selection"]))
    if ctx.get("odd") is not None:
        parts.append(f"{ctx['odd']}")
    if ctx.get("edge") is not None:
        parts.append(f"edge +{ctx['edge']}%")
    pick_line = " · ".join(parts)
    return match_line, pick_line


def _write_drawtext_file(text: str, path: str) -> str:
    """
    Текст плашки -> UTF-8 файл для drawtext textfile=.

    Через text= его передавать нельзя: '%' ломает фильтр (см. шапку
    _intro_drawtext). Файл живёт рядом с клипом сцены и чистится вместе
    с папкой job.
    """
    _ensure_dir(os.path.dirname(os.path.abspath(path)))
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return _ass_escape_path(os.path.abspath(path))


def _build_scene_overlay(ctx: dict, style: dict, base_label: str,
                         input_offset: int, dur: float = 0.0,
                         txt_prefix: str = "") -> tuple[list, list, str]:
    """
    Строит оверлей матча поверх [base_label].
    Возвращает (extra_inputs, filter_parts, out_label).

    input_offset — индекс, с которого начинать нумерацию НОВЫХ -i входов
                   (гербы). Для нормализатора это 1 (после основного -i фона).
    Если данных нет -> ([], [], base_label) (ничего не рисуем).
    """
    if not isinstance(ctx, dict):
        return [], [], base_label

    match_line, pick_line = _overlay_texts(ctx)
    if not match_line and not pick_line:
        return [], [], base_label

    home_logo, away_logo = get_match_logos(ctx)

    extra_inputs: list = []
    parts: list = []
    cur = base_label
    idx = input_offset

    # --- гербы (если найдены) ---
    home_idx = away_idx = None
    if home_logo and _valid_file(_abspath(home_logo), 256):
        extra_inputs += ["-i", _abspath(home_logo)]
        home_idx = idx
        idx += 1
    if away_logo and _valid_file(_abspath(away_logo), 256):
        extra_inputs += ["-i", _abspath(away_logo)]
        away_idx = idx
        idx += 1

    # Гербы въезжают: fade по альфе + короткий слайд сверху вниз.
    # Статичный элемент глаз перестаёт замечать через полсекунды.
    slide_y = f"{_LOGO_Y}+34*(1-min(1,t/{_ANIM_IN}))"
    if home_idx is not None:
        parts.append(
            f"[{home_idx}:v]scale={_LOGO_W}:-1,format=rgba,"
            f"fade=t=in:st=0:d={_ANIM_IN}:alpha=1[hlogo]"
        )
        parts.append(
            f"[{cur}][hlogo]overlay=x={_LOGO_MARGIN_X}:y='{slide_y}'[{cur}_hl]"
        )
        cur = f"{cur}_hl"
    if away_idx is not None:
        parts.append(
            f"[{away_idx}:v]scale={_LOGO_W}:-1,format=rgba,"
            f"fade=t=in:st=0:d={_ANIM_IN}:alpha=1[alogo]"
        )
        parts.append(
            f"[{cur}][alogo]overlay=x=W-w-{_LOGO_MARGIN_X}:y='{slide_y}'[{cur}_al]"
        )
        cur = f"{cur}_al"

    accent = _accent_color(style)

    # --- плашка названия матча (верх) ---
    if match_line and txt_prefix:
        tf = _write_drawtext_file(match_line, f"{txt_prefix}.match.txt")
        # Плашка матча выезжает снизу вверх и УХОДИТ через _MATCH_HIDE_AT:
        # в длинной сцене это единственная смена картинки, ради неё и делаем.
        hide_at = max(2.0, min(float(dur or 0.0) or _MATCH_HIDE_AT, _MATCH_HIDE_AT))
        parts.append(
            f"[{cur}]drawtext=fontfile={_OVERLAY_FONT}:"
            f"textfile='{tf}':expansion=none:"
            f"x=(w-tw)/2:y='{_MATCH_Y}+40*(1-min(1,t/{_ANIM_IN}))':"
            f"fontsize={_MATCH_FONTSIZE}:"
            f"fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=18:"
            f"enable='lt(t,{hide_at:.2f})'[{cur}_m]"
        )
        cur = f"{cur}_m"

    # --- плашка прогноза (accent, средне-низ, над субтитрами) ---
    if pick_line and txt_prefix:
        # ЗДЕСЬ И ЖИЛ БАГ: pick_line содержит '%' («edge +13.2%»), и через
        # text= фильтр молча не рисовал НИЧЕГО. Главная цифра прогноза не
        # попадала в кадр ни на одном ролике.
        tf = _write_drawtext_file(pick_line, f"{txt_prefix}.pick.txt")
        show = _PICK_SHOW_AT
        parts.append(
            f"[{cur}]drawtext=fontfile={_OVERLAY_FONT}:"
            f"textfile='{tf}':expansion=none:"
            f"x=(w-tw)/2:"
            f"y='h-{_PICK_Y_FROM_BOTTOM}+40*(1-min(1,max(0,t-{show})/{_ANIM_IN}))':"
            f"fontsize={_PICK_FONTSIZE}:"
            f"fontcolor={accent}:box=1:boxcolor=black@0.7:boxborderw=16:"
            f"enable='gt(t,{show})'[{cur}_p]"
        )
        cur = f"{cur}_p"

    return extra_inputs, parts, cur



def build_cta_clip(style: dict, out: str, dur: float = _CTA_DURATION) -> None:
    """
    Финальная карточка: лого + бренд + домен. Отдельный клип, приклеивается
    в конец. Аудио у неё нет — голосовая дорожка добивается apad в compose_final,
    поэтому тайминг субтитров не сдвигается ни на кадр.

    Логотип опционален: файла нет -> рисуем только текст (graceful).
    """
    _ensure_dir(os.path.dirname(os.path.abspath(out)))
    accent = _accent_color(style)
    logo = _abspath(_CTA_LOGO_PATH)
    use_logo = _valid_file(logo, 64)

    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *_THREADS,
        "-f", "lavfi",
        "-i", f"color=c={_CTA_BG}:s={TARGET_W}x{TARGET_H}:d={dur:.2f}:r={FPS}",
    ]
    fc = ["[0:v]format=rgba[bg]"]
    cur = "bg"

    if use_logo:
        cmd += ["-i", logo]
        fc.append(
            f"[1:v]scale={_CTA_LOGO_W}:-1,format=rgba,"
            f"fade=t=in:st=0.05:d=0.5:alpha=1[lg]"
        )
        fc.append(f"[{cur}][lg]overlay=x=(W-w)/2:y='560+40*(1-min(1,t/0.5))'[c0]")
        cur = "c0"

    def _txt(label, text, y, size, color, delay):
        nonlocal cur
        a = f"if(lt(t,{delay}),0,min(1,(t-{delay})/0.4))"
        fc.append(
            f"[{cur}]drawtext=fontfile={_OVERLAY_FONT}:"
            f"text='{_escape_drawtext(text)}':x=(w-tw)/2:y={y}:"
            f"fontsize={size}:fontcolor={color}:alpha='{a}'[{label}]"
        )
        cur = label

    _txt("t1", _CTA_BRAND, 940, 96, _CTA_ACCENT, 0.15)
    fc.append(
        f"[{cur}]drawbox=x=(w-420)/2:y=1064:w=420:h=5:color={_CTA_ACCENT}@0.85:t=fill[t1b]"
    )
    cur = "t1b"
    _txt("t2", _CTA_SITE, 1110, 74, "white", 0.35)
    _txt("t3", _CTA_TAGLINE, 1245, 40, "white@0.7", 0.55)

    # setsar=1 обязателен: xfade требует совпадения SAR у обоих входов.
    # Сцены нормализуются с setsar=1, а CTA собирался без него — при
    # включённых переходах ffmpeg падал бы на «Input link parameters do
    # not match» ровно на последнем стыке.
    fc.append(f"[{cur}]setsar=1,format=yuv420p[vout]")

    cmd += [
        "-filter_complex", ";".join(fc),
        "-map", "[vout]",
        "-t", f"{dur:.2f}", "-r", str(FPS),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-pix_fmt", "yuv420p", out,
    ]
    _run_ffmpeg(cmd, _CLIP_TIMEOUT, "build_cta_clip")
    if not _valid_file(out):
        raise ComposeError(f"CTA-карточка пуста: {out}")


def _build_overlay_chain(overlays: list) -> str:
    """style['overlays'] -> цепочка ffmpeg-фильтров (или '' если пусто)."""
    parts = []
    for ov in (overlays or []):
        f = _OVERLAY_FILTER.get(ov)
        if f:
            parts.append(f)
        else:
            logger.warning("compose: неизвестный overlay=%r -> пропуск", ov)
    return ",".join(parts)


# --- Музыка + ducking (крутибельно на слух) ---
_MUSIC_VOLUME   = 0.04   # базовая громкость фоновой музыки (0..1)
_DUCK_THRESHOLD = 0.02   # sidechaincompress: порог срабатывания от голоса
_DUCK_RATIO     = 8      # сила приглушения музыки под голос
_DUCK_RELEASE   = 300    # мс, плавность возврата громкости после голоса
_MUSIC_FADE     = 1.5    # сек, afade in музыки


def _ass_time(t: float) -> str:
    """Секунды -> H:MM:SS.cc (формат .ass)."""
    t = max(0.0, t)
    h = int(t // 3600); m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def _parse_ass_time(v: str) -> float:
    h, m, s = v.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def _shift_ass_for_xfade(ass_path: str, scene_durations: list,
                         xf_dur: float, out_path: str) -> str:
    """
    Сдвинуть таймкоды субтитров под сжатие таймлайна от xfade.

    Каждый переход укорачивает ролик на xf_dur. Реплика, которая по
    исходному таймлайну попадает в сцену i, в новом начинается на i*xf_dur
    раньше. Без этой правки текст к концу ролика уезжал бы вперёд на
    (n-1)*xf_dur — на 5 сценах и 0.3с это почти полторы секунды рассинхрона
    с губами/голосом.

    Возвращает путь к сдвинутому файлу (или исходный, если сдвигать нечего).
    """
    if not scene_durations or xf_dur <= 0:
        return ass_path
    # Границы сцен по ИСХОДНОМУ таймлайну (до сжатия)
    bounds, acc = [], 0.0
    for d in scene_durations:
        acc += float(d)
        bounds.append(acc)

    def scene_of(t: float) -> int:
        for i, b in enumerate(bounds):
            if t < b:
                return i
        return len(bounds) - 1

    out_lines = []
    with open(ass_path, encoding="utf-8") as f:
        for line in f:
            if not line.startswith("Dialogue:"):
                out_lines.append(line)
                continue
            head, _, rest = line.partition(":")
            fields = rest.split(",", 9)
            if len(fields) < 10:
                out_lines.append(line)
                continue
            try:
                st = _parse_ass_time(fields[1])
                en = _parse_ass_time(fields[2])
            except (ValueError, IndexError):
                out_lines.append(line)
                continue
            shift = scene_of(st) * xf_dur
            fields[1] = _ass_time(st - shift)
            fields[2] = _ass_time(en - shift)
            out_lines.append(f"{head}:" + ",".join(fields))

    with open(out_path, "w", encoding="utf-8") as f:
        f.writelines(out_lines)
    logger.info("compose: субтитры сдвинуты под xfade (%.2fs x%d)",
                xf_dur, max(0, len(scene_durations) - 1))
    return out_path


def compose_final(
    scene_clips: list,          # list[str] нормализованных клипов (порядок сцен)
    audio_specs: list,          # list[(audio_path, offset_sec)] по сценам
    subtitles_ass: Optional[str],
    overlays: list,
    out_path: str,
    music_path: Optional[str] = None,
    cta_clip: Optional[str] = None,
    scene_durations: Optional[list] = None,   # длительности сцен (сек) — нужны xfade
    style: Optional[dict] = None,             # xfade / xfade_dur из пресета стиля
) -> None:
    """
    Собирает финал:
      1) склейка клипов: xfade (кросс-переход) при style['xfade_dur']>0 и
         переданных scene_durations, иначе concat ВСТЫК (старое поведение);
      2) микс аудио: каждая дорожка adelay на offset*1000 мс -> amix;
      3) burn-in .ass (subtitles=), затем overlays (vignette/grain);
      4) H.264 yuv420p + AAC -> атомарный .part -> replace.

    Все входы -> одним ffmpeg с filter_complex. Один тяжёлый процесс здесь
    оправдан (это финал), но под nice+threads+timeout.
    """
    if not scene_clips:
        raise ComposeError("compose_final: нет клипов сцен")
    if len(scene_clips) != len(audio_specs):
        raise ComposeError(
            f"compose_final: клипов={len(scene_clips)} != аудио={len(audio_specs)}"
        )

    _ensure_dir(os.path.dirname(os.path.abspath(out_path)))
    tmp = out_path + ".part"

    # watermark: только если файл реально есть (graceful)
    _wm_abs = _abspath(_WATERMARK_PATH)
    use_wm = _valid_file(_wm_abs, min_bytes=64)
    if not use_wm:
        logger.info("compose: watermark %r отсутствует -> без лого", _WATERMARK_PATH)

    inputs: list = []
    # CTA-карточка — ДОПОЛНИТЕЛЬНЫЙ видео-клип в конец. Видео-входов становится
    # больше, чем аудио, поэтому индексы считаем раздельно (n_v / n_a), а не 2*n.
    all_clips = list(scene_clips) + ([cta_clip] if cta_clip else [])
    n_v = len(all_clips)
    n_a = len(audio_specs)
    n = n_v                       # concat идёт по всем видео-клипам

    for clip in all_clips:
        inputs += ["-i", _abspath(clip)]
    for (apath, _off) in audio_specs:
        inputs += ["-i", _abspath(apath)]
    wm_input_idx = n_v + n_a
    if use_wm:
        inputs += ["-i", _wm_abs]

    # музыка-вход ПОСЛЕ watermark -> не сдвигает [i:v]/[n+idx:a]/wm
    use_music = bool(music_path) and _valid_file(_abspath(music_path), min_bytes=1024)
    music_input_idx = wm_input_idx + (1 if use_wm else 0)
    if use_music:
        inputs += ["-i", _abspath(music_path)]
    elif music_path:
        logger.info("compose: music %r невалиден -> без музыки", music_path)

    # --- видео-цепочка: xfade (кросс-переходы) или concat (встык) ---
    #
    # ПОЧЕМУ РАНЬШЕ БЫЛ concat: тайминг аудио и субтитров задан абсолютно
    # (offset[i] = Σdur[0..i-1]). concat совпадает с ним побитово. xfade же
    # СЖИМАЕТ таймлайн: каждый переход длиной D съедает D секунд, и к концу
    # ролика субтитры уезжали бы на (n-1)*D вперёд.
    #
    # ЧТО СДЕЛАНО СЕЙЧАС: сжатие считается честно и компенсируется во ВСЕХ
    # трёх местах сразу — видео (offset перехода), аудио (adelay) и
    # субтитры (сдвиг таймкодов .ass). Сцена i начинается на i*D раньше.
    # Без этой тройной компенсации губы разъезжались бы со звуком.
    xf_dur = float((style or {}).get("xfade_dur") or 0.0)
    xf_type = (style or {}).get("xfade") or "fade"
    # Клипов может быть больше, чем сцен: CTA-карточка идёт последней.
    # Её длительность фиксирована (_CTA_DURATION) и обязана попасть в
    # расчёт оффсетов, иначе последний переход встанет не туда.
    _durs = list(scene_durations or [])
    if cta_clip and len(_durs) == n_v - 1:
        _durs.append(_CTA_DURATION)
    scene_durations = _durs if len(_durs) == n_v else None
    # Переход не должен съесть больше половины самой короткой сцены,
    # иначе кадр не успевает «пожить» и получается мельтешение.
    if xf_dur > 0 and scene_durations:
        xf_dur = min(xf_dur, min(scene_durations) / 2.0)
    use_xfade = xf_dur > 0.05 and n >= 2 and bool(scene_durations)

    fc_parts: list = []
    if use_xfade:
        # Попарная цепочка: [0][1]->[x1], [x1][2]->[x2], ...
        # offset k-го перехода = (сумма длительностей 0..k) - (k+1)*D
        cur = "0:v"
        acc = 0.0
        for k in range(1, n):
            acc += float(scene_durations[k - 1])
            off = acc - k * xf_dur
            nxt = f"xf{k}"
            fc_parts.append(
                f"[{cur}][{k}:v]xfade=transition={xf_type}:"
                f"duration={xf_dur:.3f}:offset={max(0.0, off):.3f}[{nxt}]"
            )
            cur = nxt
        fc_parts.append(f"[{cur}]null[vcat]")
        logger.info("compose: xfade %s %.2fs x%d переходов", xf_type, xf_dur, n - 1)
    else:
        v_labels = "".join(f"[{i}:v]" for i in range(n))
        fc_parts.append(f"{v_labels}concat=n={n}:v=1:a=0[vcat]")

    vcur = "vcat"
    # burn-in субтитры
    if subtitles_ass and _valid_file(_abspath(subtitles_ass)):
        ass_abs = _abspath(subtitles_ass)
        if use_xfade:
            ass_abs = _shift_ass_for_xfade(
                ass_abs, scene_durations, xf_dur, ass_abs + ".xf.ass")
        fc_parts.append(f"[{vcur}]subtitles='{_ass_escape_path(ass_abs)}'[vsub]")
        vcur = "vsub"
    else:
        logger.warning("compose: .ass отсутствует/пуст -> без субтитров")

    # overlays
    ov_chain = _build_overlay_chain(overlays)
    if ov_chain:
        fc_parts.append(f"[{vcur}]{ov_chain}[vout]")
        vcur = "vout"

    # watermark поверх всего видео (правый верх, не конфликтует с субтитрами внизу)
    if use_wm:
        fc_parts.append(
            f"[{wm_input_idx}:v]scale={_WATERMARK_WIDTH}:-1[wm]"
        )
        fc_parts.append(
            f"[{vcur}][wm]overlay=W-w-{_WATERMARK_MARGIN}:{_WATERMARK_MARGIN}[vwm]"
        )
        vcur = "vwm"

    # --- аудио-цепочка: adelay по offset -> amix ---
    a_labels = []
    for idx, (_apath, off) in enumerate(audio_specs):
        ain = n + idx  # аудио-входы идут после видео
        # Компенсация xfade: сцена idx начинается на idx*D раньше, потому
        # что каждый предыдущий переход сжал таймлайн на D.
        off_adj = float(off) - (idx * xf_dur if use_xfade else 0.0)
        delay_ms = int(round(max(0.0, off_adj) * 1000))
        lbl = f"a{idx}"
        fc_parts.append(
            f"[{ain}:a]adelay={delay_ms}|{delay_ms},aresample=async=1[{lbl}]"
        )
        a_labels.append(f"[{lbl}]")
    # голосовой микс -> промежуточный [voicemix]
    if len(a_labels) == 1:
        fc_parts.append(f"{a_labels[0]}anull[voicemix]")
    else:
        fc_parts.append(
            "".join(a_labels)
            + f"amix=inputs={len(a_labels)}:normalize=0:dropout_transition=0[voicemix]"
        )

    if use_music:
        # ducking: голос давит музыку (sidechaincompress), затем сводим
        # Голос к фиксированному уровню ДО сведения: иначе баланс с
        # музыкой плывёт при любой правке _VOICE_FX (см. 31.08.2026).
        fc_parts.append("[voicemix]loudnorm=I=-16:TP=-1.5:LRA=11[vnorm]")
        fc_parts.append("[vnorm]asplit=2[vmain][vkey]")
        fc_parts.append(
            f"[{music_input_idx}:a]volume={_MUSIC_VOLUME},"
            f"afade=t=in:st=0:d={_MUSIC_FADE}[mraw]"
        )
        fc_parts.append(
            f"[mraw][vkey]sidechaincompress="
            f"threshold={_DUCK_THRESHOLD}:ratio={_DUCK_RATIO}:release={_DUCK_RELEASE}[ducked]"
        )
        fc_parts.append(
            "[vmain][ducked]amix=inputs=2:normalize=0:dropout_transition=0[apre]"
        )
    else:
        fc_parts.append("[voicemix]anull[apre]")  # без музыки = прежнее поведение

    # apad добивает аудио тишиной -> оно всегда длиннее видео, и -shortest
    # режет вывод ПО ВИДЕО. Без этого CTA-карточка обрезалась бы по концу речи.
    # ГРОМКОСТЬ. Замер готовых роликов (29.08.2026): I = -20.5 LUFS при
    # норме площадок ~-14. YouTube/IG громкое приглушают, но тихое НЕ
    # поднимают — наш ролик звучал на 6.5 дБ тише всего, что зритель
    # слушал до него. В ленте это читается как «звук пропал» и даёт
    # мгновенный свайп, а свайпы в первую секунду убивают раздачу.
    # TP=-1.5 — запас по пикам, чтобы кодек площадки не клиппил.
    # loudnorm отдаёт 192 кГц -> aresample возвращает 48 кГц для AAC.
    fc_parts.append(
        "[apre]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000,apad[aout]"
    )

    filter_complex = ";".join(fc_parts)

    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        *_THREADS,
        *inputs,
        "-filter_complex", filter_complex,
        "-map", f"[{vcur}]", "-map", "[aout]",
        "-r", str(FPS),
        "-c:v", "libx264", "-preset", _X264_PRESET, "-crf", _X264_CRF,
        "-maxrate", "10M", "-bufsize", "20M",   # кап битрейта: файл ~45-55MB
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", _AUDIO_BITRATE,
        "-movflags", "+faststart",
        "-f", "mp4",              # tmp = *.part -> контейнер задаём явно
        "-shortest",
        tmp,
    ]
    _run_ffmpeg(cmd, _FINAL_TIMEOUT, "compose_final")

    if not _valid_file(tmp):
        raise ComposeError("compose_final: финал пуст")
    os.replace(tmp, _abspath(out_path))


# =====================================================================
# Оркестратор: полный рендер из job-данных (чистая функция)
# =====================================================================
def render_video(
    scenes: list,                 # job.scenes (audio_path/duration_sec/start_offset_sec)
    backgrounds: dict,            # job.background_paths (scenes[].kind/path)
    subtitles_ass: Optional[str], # job.subtitles_path
    style: dict,                  # get_style(job.style)
    work_dir: str,                # jobs/{id}/render — temp клипы
    out_path: str,                # jobs/{id}/output.mp4
    progress_cb=None,
    music_path: Optional[str] = None,
) -> ComposeResult:
    """
    Полный рендер (Фаза A + B) + валидация результата ffprobe. Чистая функция.
    Бросает ComposeError на любой доменной проблеме сборки.

    progress_cb(done:int, total:int) — опц., для прогресс-бара job.
    """
    if not isinstance(scenes, list) or not scenes:
        raise ComposeError("render_video: пустые scenes")
    bg_list = (backgrounds or {}).get("scenes") or []
    if len(bg_list) != len(scenes):
        raise ComposeError(
            f"render_video: сцен={len(scenes)} != фонов={len(bg_list)} (рассинхрон)"
        )

    kenburns = float(style.get("kenburns_zoom", 1.1))
    overlays = style.get("overlays", [])

    _ensure_dir(work_dir)
    # идемпотентность: чистим прошлые клипы render-папки
    for f in os.listdir(work_dir):
        if (f.startswith("scene_") or f == "cta.mp4") and f.endswith(".mp4"):
            try:
                os.remove(os.path.join(work_dir, f))
            except OSError:
                pass

    # индексируем фоны по index (не полагаемся только на порядок)
    bg_by_index = {}
    for b in bg_list:
        try:
            bg_by_index[int(b.get("index"))] = b
        except (TypeError, ValueError):
            pass

    total = len(scenes) + 1  # +1 за финал
    scene_clips: list = []
    audio_specs: list = []

    # --- ФАЗА A ---
    for i, sc in enumerate(scenes):
        if not isinstance(sc, dict):
            raise ComposeError(f"render_video: сцена {i} не dict")
        dur = float(sc.get("duration_sec") or 0.0)
        if dur <= 0:
            raise ComposeError(f"render_video: сцена {i} без duration_sec")
        audio_path = sc.get("audio_path")
        if not audio_path:
            raise ComposeError(f"render_video: сцена {i} без audio_path")
        offset = float(sc.get("start_offset_sec") or 0.0)

        bg = bg_by_index.get(i)
        if not bg:
            raise ComposeError(f"render_video: нет фона для сцены {i}")
        bg_kind = bg.get("kind") or ""
        bg_path = bg.get("path") or ""

        clip = os.path.join(work_dir, f"scene_{i}.mp4")
        # Текст интро берём из сцены 0: on_screen «плакатнее» narration,
        # но если его нет — озвучка тоже годится. Обрезку и перенос
        # делает _intro_drawtext.
        _intro = None
        if i == 0:
            _intro = (sc.get('on_screen') or sc.get('narration') or '').strip() or None
        normalize_scene_clip(
            bg_kind, bg_path, dur, clip, kenburns,
            scene_index=i,
            overlay_ctx=(scenes[i].get('match_ctx')
                         if i < len(scenes) and isinstance(scenes[i], dict) else None),
            style=style,
            intro_text=_intro,
        )
        scene_clips.append(clip)
        audio_specs.append((audio_path, offset))

        if progress_cb:
            progress_cb(i + 1, total)

    # --- CTA-карточка (graceful: сбой не должен ронять готовый ролик) ---
    cta_clip = None
    if style.get("cta_card", True):
        try:
            cta_path = os.path.join(work_dir, "cta.mp4")
            build_cta_clip(style, cta_path)
            cta_clip = cta_path
        except ComposeError as e:
            logger.warning("compose: CTA-карточка не собралась -> без неё: %s", e)

    # --- ФАЗА B ---
    compose_final(
        scene_clips=scene_clips,
        audio_specs=audio_specs,
        subtitles_ass=subtitles_ass,
        overlays=overlays,
        out_path=out_path,
        music_path=music_path,
        cta_clip=cta_clip,
        # Берём из scenes напрямую: в render_video нет накопленного списка,
        # а duration_sec — тот же источник, из которого считались offset'ы.
        scene_durations=[float(sc.get("duration_sec") or 0.0) for sc in scenes],
        style=style,
    )
    if progress_cb:
        progress_cb(total, total)

    # --- ВАЛИДАЦИЯ ---
    probe = ffprobe(out_path)
    if probe["width"] != TARGET_W or probe["height"] != TARGET_H:
        raise ComposeError(
            f"render_video: неверная геометрия {probe['width']}x{probe['height']} "
            f"(ждали {TARGET_W}x{TARGET_H})"
        )
    if probe["pix_fmt"] != "yuv420p":
        raise ComposeError(
            f"render_video: pix_fmt={probe['pix_fmt']} (нужен yuv420p для Instagram)"
        )
    if not probe["has_audio"]:
        raise ComposeError("render_video: в финале нет аудио-потока")

    logger.info(
        "compose: OK -> %s  %dx%d %s dur=%.2fs audio=%s scenes=%d",
        out_path, probe["width"], probe["height"], probe["pix_fmt"],
        probe["duration"], probe["has_audio"], len(scenes),
    )

    return ComposeResult(
        output_path=out_path,
        duration_sec=round(probe["duration"], 3),
        width=probe["width"],
        height=probe["height"],
        pix_fmt=probe["pix_fmt"],
        has_audio=probe["has_audio"],
        scene_count=len(scenes),
        meta={
            "style": style.get("key"),
            "concat_mode": "butt_join",   # xfade добавим отдельным шагом
            "overlays": list(overlays or []),
            "kenburns_zoom": kenburns,
            "fps": FPS,
            "x264_preset": _X264_PRESET,
            "x264_crf": _X264_CRF,
        },
    )
