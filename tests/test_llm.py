"""Тесты разбора ответа LLM."""
from __future__ import annotations

import pytest

from app.llm import LLMClient, LLMError


def test_parse_clean_json() -> None:
    decision = LLMClient.parse_decision(
        '{"action": "BUY", "order_type": "market", "amount": 0.1, '
        '"confidence": 0.8, "reasoning": "рост"}'
    )
    assert decision.action == "BUY"
    assert decision.amount == 0.1
    assert decision.confidence == 0.8


def test_parse_json_in_markdown_fence() -> None:
    decision = LLMClient.parse_decision(
        '```json\n{"action": "HOLD", "order_type": "market", "amount": null, '
        '"limit_price": null, "confidence": 0.1, "reasoning": "жду"}\n```'
    )
    assert decision.action == "HOLD"
    assert decision.amount is None


def test_parse_json_surrounded_by_text() -> None:
    decision = LLMClient.parse_decision(
        'Вот решение: {"action": "SELL", "order_type": "limit", "amount": 0.2, '
        '"limit_price": 99.5, "confidence": 0.6, "reasoning": "фиксация"}'
    )
    assert decision.action == "SELL"
    assert decision.limit_price == 99.5


def test_parse_invalid_raises() -> None:
    with pytest.raises(LLMError):
        LLMClient.parse_decision("не json вообще")
