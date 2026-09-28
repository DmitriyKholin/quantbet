# Замените блок vision в _step_detect (строки ~175-220) на этот:

        # SCENE VISION: детектим сцены (PySceneDetect), потом vision на каждой
        from scenedetect import open_video, SceneManager
        from scenedetect.detectors import ContentDetector
        from src.services.video.clips.vision_analyzer import analyze_moment_visual
        
        # 1. PySceneDetect (быстро, бесплатно)
        logger.info("[CLIPS-V2] %s: Running PySceneDetect on highlight", job.id)
        try:
            video = open_video(str(job.raw_path))
            manager = SceneManager()
            manager.add_detector(ContentDetector(threshold=10.0))
            manager.detect_scenes(video, show_progress=False)
            raw_scenes = manager.get_scene_list()
        except Exception as exc:
            logger.error("PySceneDetect failed: %s, fallback to segments", exc)
            # Fallback: делим на равные 15-сек сегменты
            raw_scenes = []
            t = 0.0
            while t < duration:
                from scenedetect import FrameTimecode
                start = FrameTimecode(timecode=t, fps=30)
                end = FrameTimecode(timecode=min(t + 15.0, duration), fps=30)
                raw_scenes.append((start, end))
                t += 15.0
        
        logger.info("[CLIPS-V2] %s: Detected %d scenes, running vision", job.id, len(raw_scenes))
        
        # 2. Vision анализ на каждой сцене
        work_dir = Path(job.raw_path).parent / "vision_work"
        work_dir.mkdir(exist_ok=True)
        
        vision_segments = []
        for i, (start, end) in enumerate(raw_scenes):
            t_start = start.get_seconds()
            t_end = end.get_seconds()
            
            scene_dir = work_dir / f"scene_{i}"
            
            vision = analyze_moment_visual(
                str(job.raw_path),
                t_start,
                t_end,
                job.home_team or "Команда 1",
                job.away_team or "Команда 2",
                whisper_text="",
                work_dir=scene_dir,
            )
            
            if vision and vision.confidence > 0.5:
                vision_segments.append({
                    "time": t_start,
                    "duration": t_end - t_start,
                    "event_type": vision.event_type,
                    "description": vision.description,
                    "confidence": vision.confidence,
                    "key_elements": vision.key_elements,
                })
                logger.info(
                    "[CLIPS-V2] %s: Scene %d (%.1f-%.1fs) → %s (%.2f): %s",
                    job.id, i, t_start, t_end, vision.event_type, 
                    vision.confidence, vision.description[:60]
                )
        
        logger.info(
            "[CLIPS-V2] %s: Vision complete, %d/%d scenes analyzed",
            job.id, len(vision_segments), len(raw_scenes)
        )
