"""
services/video/llm_client.py — Тонкая LLM-обёртка для видео-фабрики (Фаза 2.3a).

Зачем своя, а не analyze_with_llm/OpenRouterClient:
  - analyze_with_llm — завязан на news/injury-контур и LLMCache по матчам
    (betting-анализ, не наш кейс: мы генерим СЦЕНАРИИ).
  - OpenRouterClient.generate_risk_analysis — system-prompt захардкожен под
    betting, temperature=0.18 (нам нужна вариативность), нет json-режима.
  - call_openrouter (breakdowns) — идеальный ПАТТЕРН (urllib + json_object +
    temperature=0.82), но его extract завязан на sanitize_article (поля статьи).

Поэтому: повторяем ПРОВЕРЕННЫЙ паттерн breakdounds (urllib + response_format
json_object), но с НАШИМИ system/user промптами и НАШИМ извлечением JSON
(без article-специфики). Один способ звать LLM для видео — здесь.

Модель: env OPENROUTER_VIDEO_MODEL -> OPENROUTER_MODEL -> 'openai/gpt-4o-mini'.
Нет ключа -> честный фолбэк (None + лог), НЕ краш (как принято в проекте).
"""
from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any, Optional

from src.config import settings
from src.utils.logger import logger

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"

DEFAULT_VIDEO_MODEL = os.getenv(
    "OPENROUTER_VIDEO_MODEL",
    os.getenv("OPENROUTER_MODEL", "openai/gpt-4o-mini"),
)

def _extract_json(content: str) -> dict[str, Any]:
    """
    Извлекает JSON-объект из ответа LLM. Идея из breakdowns.extract_json_from_llm,
    но БЕЗ sanitize_article (у нас свои поля — сцены, не статьи).
    Снимает ```json-обёртку, парсит; фолбэк — регекс {...}. Бросает ValueError,
    если JSON не найден (вызывающий решит, что делать).
    """
    c = content.strip()
    c = re.sub(r"^```(?:json)?\s*", "", c)
    c = re.sub(r"\s*```$", "", c)

    try:
        parsed = json.loads(c)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass

    m = re.search(r"\{.*\}", c, flags=re.DOTALL)
    if m:
        parsed = json.loads(m.group(0))
        if isinstance(parsed, dict):
            return parsed

    raise ValueError("LLM вернул не-JSON контент для видео-скрипта")

def _build_user_message(text: str, images: list[str] | None) -> dict:
    """
    Строит user message с поддержкой vision (images в base64).
    Если images None — простой текстовый message.
    """
    if not images:
        return {"role": "user", "content": text}
    
    # Vision message: content — массив с text и images
    content = [{"type": "text", "text": text}]
    for img_base64 in images:
        content.append({
            "type": "image_url",
            "image_url": {"url": f"data:image/jpeg;base64,{img_base64}"}
        })
    
    return {"role": "user", "content": content}

def _build_payload(
    system_prompt: str,
    user_prompt: str,
    model: str,
    temperature: float,
    max_tokens: int,
    images: list[str] | None = None,
) -> dict:
    """Собирает payload запроса (вынесено для тестируемости без сети)."""
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            _build_user_message(user_prompt, images),
        ],
        "temperature": temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }

def call_llm(
    system_prompt: str,
    user_prompt: str,
    temperature: float = 0.8,
    max_tokens: int = 1800,
    model: Optional[str] = None,
    timeout: int = 90,
    images: list[str] | None = None,
) -> Optional[dict]:
    """
    Зовёт LLM и возвращает распарсенный JSON-объект (dict) или None.
    
    Args:
        system_prompt: системный промпт
        user_prompt: пользовательский промпт
        temperature: креативность (0.8 по умолчанию для вариативности)
        max_tokens: лимит токенов ответа
        model: модель (по умолчанию из env)
        timeout: таймаут запроса в секундах
        images: список base64-encoded изображений для vision (опционально)
    
    Returns:
        dict с ответом LLM или None при ошибке
    
    temperature=0.8 по умолчанию — вариативность (против однообразия/бана).
    Нет API-ключа -> None + лог (честный фолбэк, не краш).
    Ошибка сети/парсинга -> None + лог (вызывающий решит: ретрай/фолбэк).
    """
    api_key = getattr(settings, "OPENROUTER_API_KEY", "") or os.getenv("OPENROUTER_API_KEY", "")
    if not api_key:
        logger.warning("video/llm_client: нет OPENROUTER_API_KEY -> скрипт не сгенерирован (фолбэк).")
        return None

    use_model = model or DEFAULT_VIDEO_MODEL
    payload = _build_payload(system_prompt, user_prompt, use_model, temperature, max_tokens, images)

    request = urllib.request.Request(
        OPENROUTER_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": os.getenv("PUBLIC_SITE_URL", "https://quantbet.ru"),
            "X-Title": "QuantBet Video",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read().decode("utf-8")
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
    except Exception as e:
        logger.warning(f"video/llm_client: ошибка вызова LLM ({use_model}): {e}")
        return None

    try:
        parsed = _extract_json(content)
        return {"content": json.dumps(parsed), "parsed": parsed}
    except Exception as e:
        logger.warning(f"video/llm_client: не удалось извлечь JSON: {e}")
        return None
