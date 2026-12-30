from __future__ import annotations

import os
import unittest
from unittest.mock import AsyncMock, patch

import httpx

from backend.providers import GeminiFailure, generate_reply


class FakeResponse:
    def __init__(self, status_code: int, body: dict[str, object]) -> None:
        self.status_code = status_code
        self.is_success = 200 <= status_code < 300
        self._body = body

    def json(self) -> dict[str, object]:
        return self._body

    async def aclose(self) -> None:
        return None


class FakeAsyncClient:
    def __init__(
        self,
        response: FakeResponse | None = None,
        error: Exception | None = None,
        responses: list[FakeResponse] | None = None,
    ) -> None:
        self.response = response
        self.error = error
        self.responses = responses or []
        self.post_count = 0

    async def __aenter__(self) -> FakeAsyncClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        return None

    async def post(self, *args: object, **kwargs: object) -> FakeResponse:
        self.post_count += 1
        if self.error:
            raise self.error
        if self.responses:
            return self.responses.pop(0)
        if self.response is None:
            raise AssertionError("A fake response or exception is required.")
        return self.response


class GeminiProviderTests(unittest.IsolatedAsyncioTestCase):
    async def test_missing_key_fails_before_making_a_request(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            with self.assertRaises(GeminiFailure) as result:
                await generate_reply("hello", [])

        self.assertEqual(result.exception.status_code, 503)
        self.assertEqual(result.exception.code, "gemini_not_configured")
        self.assertNotIn("Gemini", result.exception.message)

    async def test_provider_quota_response_is_reported_as_rate_limited(self) -> None:
        fake_client = FakeAsyncClient(FakeResponse(429, {}))
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.providers.httpx.AsyncClient", return_value=fake_client),
        ):
            with self.assertRaises(GeminiFailure) as result:
                await generate_reply("hello", [])

        self.assertEqual(result.exception.status_code, 429)
        self.assertEqual(result.exception.code, "gemini_limit_reached")

    async def test_service_unavailable_retries_once(self) -> None:
        fake_client = FakeAsyncClient(
            responses=[
                FakeResponse(503, {}),
                FakeResponse(
                    200,
                    {"candidates": [{"content": {"parts": [{"text": "Hello!"}]}}]},
                ),
            ]
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.providers.httpx.AsyncClient", return_value=fake_client),
            patch("backend.providers.asyncio.sleep", new_callable=AsyncMock) as sleep,
        ):
            answer = await generate_reply("hello", [])

        self.assertEqual(answer, "Hello!")
        self.assertEqual(fake_client.post_count, 2)
        sleep.assert_awaited_once()

    async def test_persistent_service_unavailable_is_reported_clearly(self) -> None:
        fake_client = FakeAsyncClient(FakeResponse(503, {}))
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.providers.httpx.AsyncClient", return_value=fake_client),
            patch("backend.providers.asyncio.sleep", new_callable=AsyncMock),
        ):
            with self.assertRaises(GeminiFailure) as result:
                await generate_reply("hello", [])

        self.assertEqual(result.exception.status_code, 503)
        self.assertEqual(result.exception.code, "gemini_temporarily_unavailable")
        self.assertIn("overloaded", result.exception.message)
        self.assertNotIn("Gemini", result.exception.message)
        self.assertEqual(fake_client.post_count, 2)

    async def test_read_timeout_has_a_specific_retry_message(self) -> None:
        fake_client = FakeAsyncClient(error=httpx.ReadTimeout("read timed out"))
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.providers.httpx.AsyncClient", return_value=fake_client),
        ):
            with self.assertRaises(GeminiFailure) as result:
                await generate_reply("hello", [])

        self.assertEqual(result.exception.status_code, 504)
        self.assertEqual(result.exception.code, "gemini_read_timeout")
        self.assertIn("45 seconds", result.exception.message)

    async def test_extracts_gemini_text_response(self) -> None:
        fake_client = FakeAsyncClient(
            FakeResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": "Hello!"}]}}]},
            )
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.providers.httpx.AsyncClient", return_value=fake_client),
        ):
            answer = await generate_reply("hello", [])

        self.assertEqual(answer, "Hello!")


if __name__ == "__main__":
    unittest.main()
