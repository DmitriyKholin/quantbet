"""
QuantBet Clips — composer: сборка ролика 1080x1920 (Shorts/Reels).

Структура:
  [1] клип момента 1 + watermark  (≤25 сек)
  [2] клип момента 2 + watermark  (≤25 сек)
  [3] клип момента 3 + watermark  (≤25 сек)
  [4] клип момента 4 + watermark  (опционально)
  [5] CTA-карточка                (5 сек)

Аудио:
  - TTS нарратив с аналитикой (голос p_confident)
  - Оригинальный звук матча -20 dB (атмосфера)
  - Музыка calm_ambient -26 dB
  - loudnorm I=-14

compose.py / tts.py / subtitles.py / music.py — НЕ ТРОГАЕМ, только импортируем.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Optional

from src.services.video.compose import (
    _run_ffmpeg,
    _abspath,
    _ensure_dir,
    _valid_file,
    build_cta_clip,
)
from src.services.video.tts import synthesize
from src.services.video.subtitles import build_subtitles
from src.services.video.music import pick_track
from src.services.video.styles import get_style
from src.services.video.clips.overlay import burn_watermark
from src.services.video.clips.scorer import MatchAnalytics

logger = logging.getLogger(__name__)

VOICE_PROFILE = "energetic"  # ru-RU-DariyaNeural — живой женский голос
STYLE_KEY_DEFAULT = "sport"
_MUSIC_MOOD = "energetic_beat"

# Громкости (dB)
_VOL_STADIUM = -20   # атмосфера стадиона
_VOL_TTS = -3        # нарратив доминирует
_VOL_MUSIC = -32     # музыка фоном

# CPU-friendly
_THREADS = ["-threads", "2"]


def _voice_for_scene_type(scene_type: str) -> str:
    """Профиль голоса по роли сцены. Ключи строго из formats.VOICE_PROFILES."""
    return {
        "intro": "energetic",
        "moment": "energetic",
        "outro": "confident",
        "cta": "confident",
    }.get((scene_type or "moment").lower(), VOICE_PROFILE)


class ClipsComposer:
    """Собирает clips-ролик из последовательности моментов с аналитической озвучкой."""

    FFMPEG_THREADS = 2

    def __init__(self, style_key: str = STYLE_KEY_DEFAULT,
                 voice: str = VOICE_PROFILE):
        self.style = get_style(style_key)
        self.voice = voice
        self._cta_func = build_cta_clip   # build_cta_clip(style, out, dur)

    # ------------------------------------------------------------------
    # Масштабирование 16:9 → 9:16
    # ------------------------------------------------------------------

    # ------------------------------------------------------------------
    # Timeline композиция (для хайлайтов с vision_segments)
    # ------------------------------------------------------------------

    def compose_timeline(
        self,
        analytics,
        full_video_path: str,
        script_scenes: list[dict],
        out_path: str,
        work_dir: str,
    ) -> str:
        """
        Композиция хайлайта с озвучкой по таймкодам.
        
        Структура:
          1. Масштабирование 16:9 → 9:16
          2. Генерация TTS для каждой сцены
          3. Наложение TTS как overlay audio (pan mono→stereo)
          4. Watermark
        """
        import os
        import shutil
        from pathlib import Path
        
        work = Path(work_dir)
        work.mkdir(parents=True, exist_ok=True)
        
        logger.info("[COMPOSE] Timeline mode: %d scenes", len(script_scenes))
        
        # 1. Масштабирование
        scaled = str(work / "scaled.mp4")
        self._scale_to_vertical(full_video_path, scaled)
        
        # 2. Генерация TTS для каждой сцены
        tts_segments = []
        for i, scene in enumerate(script_scenes):
            if not scene.get("narration"):
                continue
            
            tts_path = str(work / f"tts_{i}.mp3")
            synthesize(
                text=scene["narration"],
                voice_profile=self.voice,
                out_path=tts_path,
            )
            tts_segments.append({
                "path": tts_path,
                "start_time": scene.get("video_time", 0.0),
            })
        
        if not tts_segments:
            # Нет озвучки — просто watermark на scaled
            logger.warning("[COMPOSE] No TTS segments, watermark only")
            watermarked = str(work / "timeline_watermarked.mp4")
            burn_watermark(scaled, watermarked, timeout=600)
            shutil.move(watermarked, out_path)
            return out_path
        
        # 3. Audio mix: исходный звук стадиона + TTS overlay
        audio_inputs = [scaled]
        for seg in tts_segments:
            audio_inputs.append(seg["path"])
        
        cmd = ["ffmpeg", "-y", *_THREADS]
        
        for inp in audio_inputs:
            cmd.extend(["-i", inp])
        
        # Фильтр: стадион (может быть mono/stereo) + TTS (mono→stereo)
        # pan=stereo|c0=c0|c1=c0 дублирует mono в оба канала или оставляет stereo как есть
        audio_filter = (
            f"[0:a]pan=stereo|c0=c0|c1=c1,volume={_VOL_STADIUM}dB[stadium];"
        )
        
        for i, seg in enumerate(tts_segments, 1):
            delay_ms = int(seg["start_time"] * 1000)
            # pan mono→stereo: c0=c0, c1=c0 (левый=правый=моно)
            audio_filter += (
                f"[{i}:a]pan=stereo|c0=c0|c1=c0,volume={_VOL_TTS}dB,"
                f"adelay={delay_ms}|{delay_ms}[tts{i}];"
            )
        
        # Суммируем все
        mix_inputs = "[stadium]"
        for i in range(1, len(tts_segments) + 1):
            mix_inputs += f"[tts{i}]"
        
        num_inputs = len(tts_segments) + 1
        audio_filter += (
            f"{mix_inputs}amix=inputs={num_inputs}:duration=first[mixed];"
            "[mixed]loudnorm=I=-14:TP=-1.5:LRA=11[audio]"
        )
        
        timeline_audio = str(work / "timeline_audio.mp4")
        cmd.extend([
            "-filter_complex", audio_filter,
            "-map", "0:v",
            "-map", "[audio]",
            "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            timeline_audio
        ])
        
        logger.debug("[COMPOSE] Audio filter: %s", audio_filter)
        logger.info("[COMPOSE] ffmpeg command: %s", " ".join(cmd))
        _run_ffmpeg(cmd, timeout=300, what="timeline_audio_mix")
        
        # 4. Watermark
        watermarked = str(work / "timeline_watermarked.mp4")
        burn_watermark(timeline_audio, watermarked, timeout=600)
        
        # 5. Финальная копия
        shutil.move(watermarked, out_path)
        
        logger.info("[COMPOSE] Timeline composition done: %s", out_path)
        return out_path

    def _scale_to_vertical(self, input_path: str, output_path: str) -> str:
        """Центральный crop по ширине, scale до 1080x1920, fps=30."""
        # Определяем длительность для расчёта таймаута
        import subprocess
        try:
            r = subprocess.run(
                ["ffprobe", "-v", "error", "-show_entries", "format=duration",
                 "-of", "default=noprint_wrappers=1:nokey=1", input_path],
                capture_output=True, text=True, timeout=30
            )
            duration = float(r.stdout.strip() or 0.0)
        except Exception:
            duration = 60.0  # fallback
        
        # Таймаут = duration * 2 + 60 сек буфера (минимум 180 сек)
        timeout = max(180, int(duration * 2 + 60))
        
        fc = (
            "[0:v]crop=ih*9/16:ih:(iw-ih*9/16)/2:0,"
            "scale=1080:1920:flags=lanczos,setsar=1,fps=30[out]"
        )
        cmd = [
            "ffmpeg", "-y", *_THREADS,
            "-i", input_path,
            "-filter_complex", fc,
            "-map", "[out]",
            "-map", "0:a?",  # копируем аудио если есть
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",  # перекодируем аудио в aac
            output_path,
        ]
        logger.debug("Scaling %s (duration=%.1fs, timeout=%ds)", input_path, duration, timeout)
        _run_ffmpeg(cmd, timeout=timeout, what="scale_to_vertical")
        return output_path

    # ------------------------------------------------------------------
    # Нарратив
    # ------------------------------------------------------------------

    def _build_narration_scenes(
        self,
        analytics: MatchAnalytics,
        moments,          # list[ScoredMoment]
        moment_durations: list[float],
    ) -> list[dict]:
        """
        ТВ-стиль комментария для хайлайтов.
        """
        home = analytics.home_team
        away = analytics.away_team

        scenes = []

        # Вводная — энергично, по-телевизионному
        intro = f"{home} принимают {away}!"
        if analytics.prob_1:
            intro += f" Наша модель даёт {analytics.prob_1:.0f}% на победу хозяев."
        
        scenes.append({
            "narration": intro,
            "duration_hint": min(moment_durations[0], 5.0) if moment_durations else 4.0,
        })

        # Комментарий к каждому моменту — короче, живее
        for i, moment in enumerate(moments):
            label = moment.event_label
            dur = moment_durations[i] if i < len(moment_durations) else 10.0
            
            # Убираем лишнее, оставляем суть
            text = label.replace("Опасный момент:", "").replace("Гол!", "И это гол!").strip()
            
            scenes.append({
                "narration": text,
                "duration_hint": dur,
            })

        # CTA — короче и убедительнее
        scenes.append({
            "narration": "Прогнозы, которые работают. QuantBet — ссылка в описании.",
            "duration_hint": 4.0,
        })

        return scenes

    def _synthesize_narration(
        self,
        narration_scenes: list[dict],
        work_dir: Path,
        max_total_sec: Optional[float] = None,
    ) -> list[dict]:
        """
        Озвучивает каждую нарративную сцену через tts.synthesize.
        Возвращает список сцен с заполненным audio_path и duration_sec.

        max_total_sec: если сумма TTS превышает лимит более чем на 5%,
        все дорожки ускоряются одним коэффициентом (максимум 1.12x).
        Иначе -shortest в _mix_audio обрезал бы озвучку на полуслове.
        """
        result = []
        offset = 0.0

        for i, sc in enumerate(narration_scenes):
            text = sc["narration"]
            out_mp3 = str(work_dir / f"tts_{i}.mp3")
            tts_result = synthesize(
                text=text,
                voice_profile=_voice_for_scene_type(sc.get("type", "moment")),
                out_path=out_mp3,
            )
            dur = tts_result.duration_sec if hasattr(tts_result, "duration_sec") else sc.get("duration_hint", 5.0)
            result.append({
                "narration": text,
                "audio_path": out_mp3,
                "duration_sec": dur,
                "start_offset_sec": offset,
            })
            offset += dur

        if max_total_sec and offset > max_total_sec * 1.05:
            tempo = min(1.12, offset / max_total_sec)
            logger.warning(
                "[CLIPS] TTS %.1fs > лимит %.1fs -> atempo %.3fx",
                offset, max_total_sec, tempo,
            )
            new_offset = 0.0
            for sc in result:
                sped = sc["audio_path"].replace(".mp3", "_sped.mp3")
                _run_ffmpeg([
                    "ffmpeg", "-y", "-i", sc["audio_path"],
                    "-filter:a", f"atempo={tempo:.4f}",
                    "-c:a", "libmp3lame", "-q:a", "2", sped,
                ], timeout=60, what="atempo_narration")
                sc["audio_path"] = sped
                sc["duration_sec"] = sc["duration_sec"] / tempo
                sc["start_offset_sec"] = new_offset
                new_offset += sc["duration_sec"]
            logger.info("[CLIPS] TTS после ускорения: %.1fs", new_offset)

        return result

    # ------------------------------------------------------------------
    # Аудио-микс
    # ------------------------------------------------------------------

    def _mix_audio(
        self,
        video_path: str,        # немой видео-трек (concat)
        moment_clips: list[str],# исходные клипы с атмосферой стадиона
        tts_scenes: list[dict], # результат _synthesize_narration
        work_dir: Path,
        out_path: str,
    ) -> str:
        """
        Два аудио-слоя (оригинальный звук матча не используется — copyright):
          0. TTS нарратив (-3 dB)
          1. Музыка (-32 dB)
        loudnorm I=-14 в конце.
        """
        # TTS конкатенируем в один файл
        tts_list = str(work_dir / "tts_list.txt")
        Path(tts_list).write_text(
            "\n".join(f"file '{Path(sc['audio_path']).name}'" for sc in tts_scenes)
        )
        tts_concat = str(work_dir / "tts_all.mp3")
        _run_ffmpeg([
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", tts_list, "-c", "copy", tts_concat,
        ], timeout=60, what="concat_tts")

        # Оригинальный звук матча НЕ используем (copyright: Content ID
        # фингерпринтит аудио отдельным каналом). moment_clips оставлен в
        # сигнатуре для обратной совместимости, но больше не читается.

        # Музыка
        music_track = pick_track(mood=_MUSIC_MOOD)
        music_path = music_track.path if music_track else None

        # Финальный микс
        if music_path:
            # С музыкой (3 слоя)
            # apad на нарративе: amix=duration=first тянется бесконечно,
            # реальную длину финала задаёт -shortest по видео-дорожке.
            fc = (
                f"[1:a]volume={_VOL_TTS}dB,apad[narr];"
                f"[2:a]volume={_VOL_MUSIC}dB,aloop=loop=-1:size=2e+09[mus];"
                f"[narr][mus]amix=inputs=2:duration=first:normalize=0,"
                f"loudnorm=I=-14:TP=-2:LRA=11[aout]"
            )
            cmd = [
                "ffmpeg", "-y", *_THREADS,
                "-i", video_path,        # 0: видео без аудио
                "-i", tts_concat,        # 1: нарратив
                "-i", music_path,        # 2: музыка
                "-filter_complex", fc,
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                out_path,
            ]
        else:
            # Без музыки (2 слоя)
            fc = (
                f"[1:a]volume={_VOL_TTS}dB,apad,"
                f"loudnorm=I=-14:TP=-2:LRA=11[aout]"
            )
            cmd = [
                "ffmpeg", "-y", *_THREADS,
                "-i", video_path,
                "-i", tts_concat,
                "-filter_complex", fc,
                "-map", "0:v", "-map", "[aout]",
                "-c:v", "copy",
                "-c:a", "aac", "-b:a", "192k",
                "-shortest",
                out_path,
            ]
        _run_ffmpeg(cmd, timeout=300, what="mix_audio")
        return out_path

    # ------------------------------------------------------------------
    # Субтитры
    # ------------------------------------------------------------------

    def _render_subtitles(self, tts_scenes: list[dict],
                          video_path: str, work_dir: Path) -> str:
        """Жжёт .ass субтитры поверх готового видео."""
        ass_path = str(work_dir / "subtitles.ass")
        build_subtitles(
            scenes=tts_scenes,
            style_key=self.style["key"],
            out_path=ass_path,
        )
        out = video_path.replace(".mp4", "_sub.mp4")
        fc = f"ass='{ass_path}'"
        cmd = [
            "ffmpeg", "-y", *_THREADS,
            "-i", video_path,
            "-vf", fc,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "copy",
            out,
        ]
        _run_ffmpeg(cmd, timeout=180, what="burn_subtitles")
        return out

    # ------------------------------------------------------------------
    # Финальная сборка
    # ------------------------------------------------------------------

    def compose(
        self,
        analytics: MatchAnalytics,
        moments_with_clips: list,   # [(ScoredMoment, raw_clip_path), ...]
        out_path: str,
        work_dir: str = "/tmp/clips",
    ) -> str:
        """
        Полный цикл: scale → watermark → concat → TTS → mix audio → subtitles.

        moments_with_clips: список пар (ScoredMoment, путь к обрезанному клипу mp4).
        """
        work = Path(work_dir)
        work.mkdir(parents=True, exist_ok=True)

        # 1. Scale + watermark для каждого момента
        vertical_clips: list[str] = []
        raw_clips: list[str] = []        # для атмосферы стадиона
        moment_objs = []
        moment_durations: list[float] = []

        for i, (moment, raw_path) in enumerate(moments_with_clips):
            vert = str(work / f"{i}_vert.mp4")
            wm = str(work / f"{i}_wm.mp4")
            self._scale_to_vertical(raw_path, vert)
            burn_watermark(vert, wm)
            vertical_clips.append(wm)
            raw_clips.append(raw_path)
            moment_objs.append(moment)
            moment_durations.append(moment.scene.duration)

        # 2. CTA (без аудио — как у других роликов)
        cta_path = str(work / "cta.mp4")
        self._cta_func(self.style, cta_path)
        vertical_clips.append(cta_path)

        # 3. Конкатенируем видео-дорожки
        seg_list = str(work / "segments.txt")
        Path(seg_list).write_text("\n".join(f"file '{Path(p).name}'" for p in vertical_clips))
        video_only = str(work / "video_only.mp4")
        _run_ffmpeg([
            "ffmpeg", "-y", *_THREADS,
            "-f", "concat", "-safe", "0", "-i", seg_list,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-an",  # без аудио — добавим отдельно
            video_only,
        ], timeout=180, what="concat_video")

        # 4. Нарратив TTS
        narration_scenes = self._build_narration_scenes(
            analytics, moment_objs, moment_durations
        )
        tts_scenes = self._synthesize_narration(narration_scenes, work)

        # 5. Аудио-микс
        with_audio = str(work / "with_audio.mp4")
        self._mix_audio(video_only, raw_clips, tts_scenes, work, with_audio)

        # 6. Субтитры
        final = self._render_subtitles(tts_scenes, with_audio, work)

        # 7. Финальное копирование в out_path
        _run_ffmpeg([
            "ffmpeg", "-y", "-i", final,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            out_path,
        ], timeout=120, what="finalize")

        logger.info(
            "ClipsComposer.compose done: %d moments → %s",
            len(moments_with_clips), out_path
        )
        return out_path


    def compose_with_script(
        self,
        analytics: MatchAnalytics,
        moments_with_clips: list,
        script_scenes: list[dict],  # [{narration, duration_hint, type}, ...]
        out_path: str,
        work_dir: str = "/tmp/clips",
    ) -> str:
        """
        Сборка с готовым сценарием (из script_generator.py).
        
        Отличие от compose(): не генерирует нарратив внутри,
        а использует script_scenes напрямую для TTS.
        """
        work = Path(work_dir)
        work.mkdir(parents=True, exist_ok=True)

        # 1. Scale + watermark для каждого момента
        vertical_clips: list[str] = []
        raw_clips: list[str] = []
        
        for i, (moment, raw_path) in enumerate(moments_with_clips):
            vert = str(work / f"{i}_vert.mp4")
            wm = str(work / f"{i}_wm.mp4")
            self._scale_to_vertical(raw_path, vert)
            burn_watermark(vert, wm)
            vertical_clips.append(wm)
            raw_clips.append(raw_path)

        # 2. CTA
        cta_path = str(work / "cta.mp4")
        self._cta_func(self.style, cta_path)
        vertical_clips.append(cta_path)

        # 3. Конкатенируем видео
        seg_list = str(work / "segments.txt")
        Path(seg_list).write_text("\n".join(f"file '{Path(p).name}'" for p in vertical_clips))
        video_only = str(work / "video_only.mp4")
        _run_ffmpeg([
            "ffmpeg", "-y", *_THREADS,
            "-f", "concat", "-safe", "0", "-i", seg_list,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-an",
            video_only,
        ], timeout=180, what="concat_video")

        # 4. Синтезируем TTS из готового сценария
        # Считаем длину видео: сумма моментов + CTA.
        # Если TTS окажется длиннее, _synthesize_narration ускорит до 1.12x.
        video_dur = sum(
            m.scene.end_sec - m.scene.start_sec
            for m, _ in moments_with_clips
        ) + 1.5  # _CTA_DURATION из compose.py
        
        tts_scenes = self._synthesize_narration(script_scenes, work, max_total_sec=video_dur)

        # 5. Аудио-микс
        with_audio = str(work / "with_audio.mp4")
        self._mix_audio(video_only, raw_clips, tts_scenes, work, with_audio)

        # 6. Субтитры
        final = self._render_subtitles(tts_scenes, with_audio, work)

        # 7. Финализация
        _run_ffmpeg([
            "ffmpeg", "-y", "-i", final,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
            out_path,
        ], timeout=120, what="finalize")

        logger.info("ClipsComposer.compose_with_script done: %s", out_path)
        return out_path

