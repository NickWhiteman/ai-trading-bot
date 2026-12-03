"""Валидация и ограничение решений агента (защитный слой)."""
from __future__ import annotations

import logging
from dataclasses import dataclass

from app.config import settings
from app.schemas import AgentDecision

logger = logging.getLogger(__name__)


@dataclass
class RiskEvaluation:
    approved: bool
    reason: str | None = None


@dataclass
class MarketState:
    """Минимальный срез рынка и счёта для проверки рисков."""

    last_price: float
    base_free: float
    base_total: float
    quote_free: float
    position_amount: float = 0.0  # наша позиция из БД (источник истины)


class RiskManager:
    def evaluate(self, decision: AgentDecision, market: MarketState) -> RiskEvaluation:
        if decision.action == "HOLD":
            return RiskEvaluation(approved=True)

        if decision.order_type is None:
            return RiskEvaluation(approved=False, reason="Тип ордера (order_type) не указан")

        if decision.order_type not in settings.allowed_order_types_set:
            return RiskEvaluation(
                approved=False, reason=f"Тип ордера {decision.order_type!r} запрещён"
            )

        if decision.action not in ("BUY", "SELL"):
            return RiskEvaluation(approved=False, reason=f"Действие {decision.action!r} запрещено")

        amount = decision.amount
        if amount is None or amount <= 0:
            return RiskEvaluation(approved=False, reason="Количество (amount) должно быть > 0")

        price = self._reference_price(decision, market)
        if price is None or price <= 0:
            return RiskEvaluation(approved=False, reason="Не удалось определить цену")

        notional = amount * price

        # Минимальная сумма ордера
        if notional < settings.min_order_notional:
            return RiskEvaluation(
                approved=False,
                reason=f"Сумма ордера {notional:.2f} {settings.quote_currency} ниже минимума "
                f"{settings.min_order_notional} {settings.quote_currency}",
            )

        # Максимальная сумма ордера
        if notional > settings.max_order_notional:
            return RiskEvaluation(
                approved=False,
                reason=f"Сумма ордера {notional:.2f} {settings.quote_currency} выше лимита "
                f"{settings.max_order_notional} {settings.quote_currency}",
            )

        # Проверка по балансам
        if decision.action == "BUY":
            if notional > market.quote_free * settings.max_balance_fraction:
                return RiskEvaluation(
                    approved=False,
                    reason=f"Ордер {notional:.2f} {settings.quote_currency} превышает "
                    f"{settings.max_balance_fraction:.0%} доступных {market.quote_free:.2f} "
                    f"{settings.quote_currency}",
                )
            new_position_notional = (market.base_total + amount) * price
            if new_position_notional > settings.max_position_notional:
                return RiskEvaluation(
                    approved=False,
                    reason=f"Новая позиция {new_position_notional:.2f} {settings.quote_currency} "
                    f"выше лимита {settings.max_position_notional} {settings.quote_currency}",
                )
        else:  # SELL
            if market.position_amount <= 0:
                return RiskEvaluation(
                    approved=False, reason="Нет открытой позиции — продавать нечего"
                )
            if amount > market.position_amount:
                return RiskEvaluation(
                    approved=False,
                    reason=f"Продажа {amount} больше открытой позиции {market.position_amount}",
                )
            if settings.require_available_balance and amount > market.base_free:
                return RiskEvaluation(
                    approved=False,
                    reason=f"Недостаточно {settings.base_currency}: запрошено {amount}, "
                    f"доступно {market.base_free}",
                )

        # Отклонение лимитной цены от рынка
        if decision.order_type == "limit":
            if decision.limit_price is None or decision.limit_price <= 0:
                return RiskEvaluation(approved=False, reason="Для limit-ордера нужна limit_price > 0")
            deviation = abs(decision.limit_price - market.last_price) / market.last_price
            if deviation > settings.max_limit_price_deviation:
                return RiskEvaluation(
                    approved=False,
                    reason=f"Лимитная цена отклоняется от рынка на {deviation:.2%} "
                    f"(максимум {settings.max_limit_price_deviation:.2%})",
                )

        return RiskEvaluation(approved=True)

    @staticmethod
    def _reference_price(decision: AgentDecision, market: MarketState) -> float | None:
        if decision.order_type == "limit" and decision.limit_price:
            return decision.limit_price
        return market.last_price
