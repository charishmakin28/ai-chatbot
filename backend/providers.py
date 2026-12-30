from __future__ import annotations

import asyncio
import logging
import os
import random
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = "You are a helpful assistant. Answer clearly and accurately."
MAX_OUTPUT_TOKENS = 300


class GeminiFailure(Exception):
    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


async def generate_reply(message: str, history: list[dict[str, str]]) -> str:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        raise GeminiFailure(
            503,
            "gemini_not_configured",
            "Askora is not configured yet. Please contact the site administrator.",
        )

    model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite").strip()
    contents = [
        {
            "role": "model" if item["role"] == "assistant" else "user",
            "parts": [{"text": item["content"]}],
        }
        for item in [*history, {"role": "user", "content": message}]
    ]
    endpoint = (
        "https://generativelanguage.googleapis.com/v1beta/models/"
        f"{quote(model, safe='-_.')}:generateContent"
    )

    try:
        timeout = httpx.Timeout(
            connect=15.0,
            read=45.0,
            write=20.0,
            pool=10.0,
        )
        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(2):
                response = await client.post(
                    endpoint,
                    params={"key": api_key},
                    headers={"content-type": "application/json"},
                    json={
                        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
                        "contents": contents,
                        "generationConfig": {"maxOutputTokens": MAX_OUTPUT_TOKENS},
                    },
                )
                if response.status_code != 503 or attempt == 1:
                    break
                await response.aclose()
                await asyncio.sleep(1.0 + random.uniform(0.0, 0.25))
    except httpx.ConnectTimeout as error:
        logger.warning("Gemini connection timed out for model %s", model)
        raise GeminiFailure(
            504,
            "gemini_connect_timeout",
            "Could not connect to the AI service. Check your internet connection and try again.",
        ) from error
    except httpx.ReadTimeout as error:
        logger.warning("Gemini response timed out for model %s", model)
        raise GeminiFailure(
            504,
            "gemini_read_timeout",
            "The AI service did not respond within 45 seconds. Please try again.",
        ) from error
    except httpx.TimeoutException as error:
        logger.warning(
            "Gemini request timed out for model %s (%s)",
            model,
            type(error).__name__,
        )
        raise GeminiFailure(
            504,
            "gemini_timeout",
            "The AI request timed out. Please try again.",
        ) from error
    except httpx.RequestError as error:
        logger.warning("Gemini could not be reached")
        raise GeminiFailure(
            502,
            "gemini_unavailable",
            "Could not reach the AI service. Please try again later.",
        ) from error

    if response.status_code == 429:
        raise GeminiFailure(
            429,
            "gemini_limit_reached",
            "The AI service is busy or its available quota has been reached. Please try again later.",
        )
    if response.status_code in (401, 403):
        logger.warning("Gemini rejected the configured API key")
        raise GeminiFailure(
            502,
            "gemini_key_rejected",
            "The AI service could not authenticate the server. Please try again later.",
        )
    if response.status_code in (400, 404):
        logger.warning("Gemini rejected the model or request (HTTP %s)", response.status_code)
        raise GeminiFailure(
            502,
            "gemini_model_or_request_error",
            "The AI service could not process this request. Please try again.",
        )
    if response.status_code in (500, 502, 503, 504):
        logger.warning("Gemini is temporarily unavailable (HTTP %s)", response.status_code)
        raise GeminiFailure(
            503,
            "gemini_temporarily_unavailable",
            "The AI service is temporarily unavailable or overloaded. Please wait briefly and try again.",
        )
    if not response.is_success:
        logger.warning("Gemini returned HTTP %s", response.status_code)
        raise GeminiFailure(
            502,
            "gemini_request_failed",
            "The AI service could not complete the request. Please try again later.",
        )

    try:
        data: Any = response.json()
    except ValueError as error:
        logger.warning("Gemini returned invalid JSON")
        raise GeminiFailure(
            502,
            "gemini_invalid_response",
            "The AI service returned an invalid response.",
        ) from error

    if not isinstance(data, dict):
        raise GeminiFailure(
            502,
            "gemini_invalid_response",
            "The AI service returned an invalid response.",
        )

    candidates = data.get("candidates", [])
    first_candidate = candidates[0] if isinstance(candidates, list) and candidates else {}
    content = first_candidate.get("content", {}) if isinstance(first_candidate, dict) else {}
    parts = content.get("parts", []) if isinstance(content, dict) else []
    answer = "".join(
        part.get("text", "")
        for part in parts
        if isinstance(part, dict) and isinstance(part.get("text"), str)
    ).strip()
    if not answer:
        raise GeminiFailure(
            502,
            "gemini_empty_response",
            "Askora couldn't generate a reply. Try rephrasing your message.",
        )
    return answer
