"""Pydantic-схемы: API-ответы и решение агента."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------- Решение агента ----------

class AgentDecision(BaseModel):
    """Строгое решение, которое агент должен вернуть в JSON."""

    action: Literal["BUY", "SELL", "HOLD"] = Field(
        description="BUY — купить базовый актив, SELL — продать, HOLD — ничего не делать"
    )
    order_type: Literal["market", "limit"] | None = Field(
        default="market", description="Тип ордера: market или limit. Для HOLD может быть null"
    )
    amount: float | None = Field(
        default=None, description="Количество базового актива (например, BTC). Для market-ордера обязательно"
    )
    limit_price: float | None = Field(
        default=None, description="Лимитная цена, обязательна для limit-ордера"
    )
    confidence: float = Field(default=0.5, ge=0.0, le=1.0, description="Уверенность агента 0..1")
    reasoning: str = Field(default="", description="Краткое обоснование решения")


# ---------- Результаты исполнения ----------

class DecisionResult(BaseModel):
    """Итог одного решения агента: принято/отклонено + исполнение."""

    decision: AgentDecision
    approved: bool
    reject_reason: str | None = None
    order: dict[str, Any] | None = None
    error: str | None = None


class CycleReport(BaseModel):
    """Отчёт по одному торговому циклу агента."""

    timestamp: datetime
    symbol: str
    decision: AgentDecision | None
    decision_raw: str | None = None
    approved: bool = False
    reject_reason: str | None = None
    executed: bool = False
    order: dict[str, Any] | None = None
    error: str | None = None
    market_snapshot: dict[str, Any] = Field(default_factory=dict)


# ---------- Рыночные данные ----------

class MarketSnapshot(BaseModel):
    symbol: str
    timestamp: datetime
    ticker: dict[str, Any] | None = None
    orderbook: dict[str, Any] | None = None
    ohlcv: list[list[float]] | None = None


class AccountSnapshot(BaseModel):
    balances: dict[str, Any]
    open_orders: list[dict[str, Any]]
    positions: list[dict[str, Any]]


class LoopStatus(BaseModel):
    """Состояние автономного цикла агента."""

    running: bool
    interval_seconds: float
    cycles_completed: int = 0
    last_report: CycleReport | None = None
