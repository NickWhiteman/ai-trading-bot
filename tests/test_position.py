"""Тесты учёта позиции."""
from __future__ import annotations

from app.position import PositionState, apply_fill, position_to_context


def test_buy_builds_position_with_avg() -> None:
    pos = PositionState()
    pos = apply_fill(pos, "buy", 1.0, 100.0)
    assert pos.amount == 1.0
    assert pos.avg_entry_price == 100.0
    assert pos.realised_pnl == 0.0

    pos = apply_fill(pos, "buy", 1.0, 200.0)
    assert pos.amount == 2.0
    assert pos.avg_entry_price == 150.0


def test_sell_realizes_pnl() -> None:
    pos = PositionState(amount=2.0, avg_entry_price=150.0)
    pos = apply_fill(pos, "sell", 1.0, 180.0)
    assert pos.amount == 1.0
    assert pos.realised_pnl == 30.0
    assert pos.avg_entry_price == 150.0  # средняя цена входа не меняется при продаже


def test_sell_more_than_position_clips() -> None:
    pos = PositionState(amount=0.5, avg_entry_price=100.0)
    pos = apply_fill(pos, "sell", 2.0, 110.0)
    assert pos.amount == 0.0
    assert pos.realised_pnl == 5.0


def test_position_context() -> None:
    pos = PositionState(amount=1.0, avg_entry_price=100.0, realised_pnl=10.0)
    ctx = position_to_context(pos, 110.0)
    assert ctx["amount"] == 1.0
    assert ctx["realised_pnl"] == 10.0
    assert ctx["unrealized_pnl"] == 10.0
    assert ctx["unrealized_pnl_pct"] == 10.0
