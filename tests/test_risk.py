"""Тесты риск-менеджера."""
from __future__ import annotations

import pytest

from app import config
from app.risk import MarketState, RiskManager
from app.schemas import AgentDecision


@pytest.fixture(autouse=True)
def _isolate_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Фиксируем лимиты, чтобы тесты не зависели от .env пользователя."""
    monkeypatch.setattr(config.settings, "trading_symbol", "BTC/USDT")
    monkeypatch.setattr(config.settings, "quote_currency", "USDT")
    monkeypatch.setattr(config.settings, "max_order_notional", 100.0)
    monkeypatch.setattr(config.settings, "max_position_notional", 1000.0)
    monkeypatch.setattr(config.settings, "max_balance_fraction", 0.5)
    monkeypatch.setattr(config.settings, "min_order_notional", 1.0)
    monkeypatch.setattr(config.settings, "require_available_balance", True)
    monkeypatch.setattr(config.settings, "allowed_order_types", "market,limit")
    monkeypatch.setattr(config.settings, "max_limit_price_deviation", 0.05)


@pytest.fixture
def market() -> MarketState:
    return MarketState(
        last_price=100.0,
        base_free=1.0,
        base_total=1.0,
        quote_free=1000.0,
        position_amount=1.0,
    )


@pytest.fixture
def risk() -> RiskManager:
    return RiskManager()


def test_hold_always_approved(risk: RiskManager, market: MarketState) -> None:
    decision = AgentDecision(action="HOLD", amount=None, limit_price=None)
    result = risk.evaluate(decision, market)
    assert result.approved is True


def test_market_buy_within_limits_approved(risk: RiskManager, market: MarketState) -> None:
    decision = AgentDecision(action="BUY", order_type="market", amount=0.5)
    result = risk.evaluate(decision, market)
    assert result.approved is True


def test_order_too_large_rejected(risk: RiskManager, market: MarketState) -> None:
    decision = AgentDecision(action="BUY", order_type="market", amount=10.0)  # 1000 USDT
    result = risk.evaluate(decision, market)
    assert result.approved is False
    assert "лимита" in (result.reason or "")


def test_sell_more_than_position_rejected(risk: RiskManager) -> None:
    market = MarketState(
        last_price=100.0, base_free=0.1, base_total=0.1, quote_free=1000.0, position_amount=0.1
    )
    decision = AgentDecision(action="SELL", order_type="market", amount=0.5)
    result = risk.evaluate(decision, market)
    assert result.approved is False
    assert "больше открытой позиции" in (result.reason or "")


def test_sell_without_position_rejected(risk: RiskManager) -> None:
    market = MarketState(
        last_price=100.0, base_free=0.0, base_total=0.0, quote_free=1000.0, position_amount=0.0
    )
    decision = AgentDecision(action="SELL", order_type="market", amount=0.1)
    result = risk.evaluate(decision, market)
    assert result.approved is False
    assert "Нет открытой позиции" in (result.reason or "")


def test_limit_price_far_from_market_rejected(risk: RiskManager, market: MarketState) -> None:
    decision = AgentDecision(action="BUY", order_type="limit", amount=0.1, limit_price=150.0)
    result = risk.evaluate(decision, market)
    assert result.approved is False
    assert "отклоняется" in (result.reason or "")


def test_missing_amount_rejected(risk: RiskManager, market: MarketState) -> None:
    decision = AgentDecision(action="BUY", order_type="market", amount=None)
    result = risk.evaluate(decision, market)
    assert result.approved is False
