from __future__ import annotations

import os
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from backend.main import app
from backend.providers import GeminiFailure


class ChatApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_missing_key_is_reported_without_calling_provider(self) -> None:
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            response = self.client.post("/api/chat", json={"message": "hello"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"]["code"],
            "gemini_not_configured",
        )
        self.assertNotIn("Gemini", response.json()["detail"]["message"])

    def test_provider_quota_error_is_returned_as_http_429(self) -> None:
        provider_call = AsyncMock(
            side_effect=GeminiFailure(
                429,
                "gemini_limit_reached",
                "The AI service quota has been reached.",
            )
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.main.generate_reply", new=provider_call),
        ):
            response = self.client.post("/api/chat", json={"message": "hello"})

        self.assertEqual(response.status_code, 429)
        self.assertEqual(
            response.json()["detail"]["code"],
            "gemini_limit_reached",
        )
        provider_call.assert_awaited_once()

    def test_provider_unavailable_error_is_returned_as_http_503(self) -> None:
        provider_call = AsyncMock(
            side_effect=GeminiFailure(
                503,
                "gemini_temporarily_unavailable",
                "The AI service is temporarily unavailable or overloaded.",
            )
        )
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.main.generate_reply", new=provider_call),
        ):
            response = self.client.post("/api/chat", json={"message": "hello"})

        self.assertEqual(response.status_code, 503)
        self.assertEqual(
            response.json()["detail"]["code"],
            "gemini_temporarily_unavailable",
        )

    def test_long_assistant_reply_is_accepted_in_history(self) -> None:
        provider_call = AsyncMock(return_value="Next answer")
        assistant_reply = "Docker explanation " * 200
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}),
            patch("backend.main.generate_reply", new=provider_call),
        ):
            response = self.client.post(
                "/api/chat",
                json={
                    "message": "Explain one more thing",
                    "history": [{"role": "assistant", "content": assistant_reply}],
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["answer"], "Next answer")
        provider_call.assert_awaited_once()

    def test_user_history_keeps_the_input_length_limit(self) -> None:
        response = self.client.post(
            "/api/chat",
            json={
                "message": "hello",
                "history": [{"role": "user", "content": "x" * 1001}],
            },
        )

        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
