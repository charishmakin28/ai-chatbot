from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator

from backend.providers import GeminiFailure, generate_reply

PROJECT_ROOT = Path(__file__).resolve().parent.parent
load_dotenv(PROJECT_ROOT / ".env")

app = FastAPI(title="Askora API", version="1.0.0")

default_origins = "http://localhost:5174,http://127.0.0.1:5174"
allowed_origins = [
    origin.strip()
    for origin in os.getenv("FRONTEND_ORIGINS", default_origins).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=12000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    history: list[ChatMessage] = Field(default_factory=list, max_length=8)

    @field_validator("history")
    @classmethod
    def validate_user_history_length(
        cls,
        history: list[ChatMessage],
    ) -> list[ChatMessage]:
        if any(item.role == "user" and len(item.content) > 1000 for item in history):
            raise ValueError("User messages in history can be at most 1000 characters.")
        return history


@app.get("/")
async def home() -> dict[str, str]:
    return {"message": "Askora API is running."}


@app.get("/api/config")
async def get_config() -> dict[str, bool]:
    return {"gemini_configured": bool(os.getenv("GEMINI_API_KEY", "").strip())}


@app.post("/api/chat")
async def chat(payload: ChatRequest) -> dict[str, str]:
    history = [item.model_dump() for item in payload.history]
    try:
        answer = await generate_reply(payload.message.strip(), history)
    except GeminiFailure as error:
        raise HTTPException(
            status_code=error.status_code,
            detail={"code": error.code, "message": error.message},
        ) from error

    return {"answer": answer}
