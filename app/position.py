"""Логика учёта позиции агента: средняя цена входа, реализованный PnL."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class PositionState:
    amount: float = 0.0
    avg_entry_price: float = 0.0
    realised_pnl: float = 0.0


def apply_fill(
    position: PositionState, side: str, filled: float, price: float
) -> PositionState:
    """Применяет исполнение ордера к позиции (FIFO-логика на споте не нужна)."""
    if filled <= 0 or price <= 0:
        return position

    if side == "buy":
        new_amount = position.amount + filled
        new_avg = (
            (position.amount * position.avg_entry_price + filled * price) / new_amount
            if new_amount > 0
            else 0.0
        )
        return PositionState(
            amount=new_amount,
            avg_entry_price=new_avg,
            realised_pnl=position.realised_pnl,
        )

    if side == "sell":
        sold = min(filled, position.amount)
        if sold <= 0:
            return position
        pnl = (
            (price - position.avg_entry_price) * sold
            if position.avg_entry_price > 0
            else 0.0
        )
        return PositionState(
            amount=position.amount - sold,
            avg_entry_price=position.avg_entry_price,
            realised_pnl=position.realised_pnl + pnl,
        )

    return position


def position_to_context(position: PositionState, last_price: float) -> dict:
    """Представление позиции для передачи агенту."""
    has_position = position.amount > 0
    unrealized = (
        (last_price - position.avg_entry_price) * position.amount
        if has_position and position.avg_entry_price > 0
        else 0.0
    )
    unrealized_pct = (
        (last_price - position.avg_entry_price) / position.avg_entry_price * 100
        if has_position and position.avg_entry_price > 0
        else 0.0
    )
    return {
        "amount": position.amount,
        "avg_entry_price": position.avg_entry_price,
        "realised_pnl": position.realised_pnl,
        "last_price": last_price,
        "unrealized_pnl": unrealized,
        "unrealized_pnl_pct": unrealized_pct,
    }
