"""Клиент LLM через OpenAI-совместимый Chat Completions API."""
from __future__ import annotations

import json
import logging
import re
from typing import Any

import httpx
from pydantic import ValidationError

from app.config import settings
from app.prompts import SYSTEM_PROMPT, build_user_prompt
from app.schemas import AgentDecision

logger = logging.getLogger(__name__)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL)
_JSON_BRACES_RE = re.compile(r"\{.*\}", re.DOTALL)


class LLMError(RuntimeError):
    """Ошибка обращения к LLM или разбора ответа."""


class LLMClient:
    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            base_url=settings.llm_base_url,
            timeout=settings.llm_timeout_seconds,
            headers={"Authorization": f"Bearer {settings.llm_api_key}"},
        )

    async def __aenter__(self) -> "LLMClient":
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._client.aclose()

    async def decide(self, context: dict[str, Any]) -> tuple[AgentDecision, str]:
        """Запрашивает решение агента и возвращает (решение, сырой ответ)."""
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": build_user_prompt(context)},
        ]
        payload: dict[str, Any] = {
            "model": settings.llm_model,
            "messages": messages,
            "temperature": settings.llm_temperature,
        }

        response = await self._chat_completion(payload)
        content = response["choices"][0]["message"]["content"]
        decision = self.parse_decision(content)
        return decision, content

    async def _chat_completion(self, payload: dict[str, Any]) -> dict[str, Any]:
        # Большинство OpenAI-совместимых серверов поддерживают JSON mode.
        try:
            return await self._post({**payload, "response_format": {"type": "json_object"}})
        except httpx.HTTPStatusError:
            logger.warning("JSON mode не поддерживается, повторяем без response_format")
            return await self._post(payload)

    async def _post(self, payload: dict[str, Any]) -> dict[str, Any]:
        resp = await self._client.post("/chat/completions", json=payload)
        resp.raise_for_status()
        return resp.json()

    @staticmethod
    def parse_decision(raw: str) -> AgentDecision:
        """Извлекает JSON из ответа LLM и валидирует его."""
        text = raw.strip()
        candidates = [text]

        block_match = _JSON_BLOCK_RE.search(text)
        if block_match:
            candidates.insert(0, block_match.group(1).strip())
        braces_match = _JSON_BRACES_RE.search(text)
        if braces_match:
            candidates.insert(0, braces_match.group(0).strip())

        errors: list[str] = []
        for candidate in candidates:
            try:
                data = json.loads(candidate)
                return AgentDecision.model_validate(data)
            except (json.JSONDecodeError, ValidationError) as exc:
                errors.append(str(exc))

        raise LLMError(f"Не удалось разобрать JSON-решение LLM: {errors[:1]}")
