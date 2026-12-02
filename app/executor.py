"""Исполнение решений агента на бирже."""
from __future__ import annotations

import logging
from typing import Any

from app.config import settings
from app.exchange import ExchangeClient
from app.risk import MarketState
from app.schemas import AgentDecision

logger = logging.getLogger(__name__)


class OrderExecutor:
    def __init__(self, exchange: ExchangeClient) -> None:
        self._exchange = exchange

    async def execute(self, decision: AgentDecision, market: MarketState) -> dict[str, Any]:
        """Исполняет решение. Возвращает сырой ответ биржи."""
        side = decision.action.lower()  # buy / sell
        if decision.order_type == "market":
            amount = await self._exchange.amount_to_precision(decision.amount)
            logger.info("Market %s %s %s", side, amount, settings.base_currency)
            return await self._exchange.create_market_order(side, amount)

        price = await self._exchange.price_to_precision(decision.limit_price)
        amount = await self._exchange.amount_to_precision(decision.amount)
        logger.info("Limit %s %s %s @ %s", side, amount, settings.base_currency, price)
        return await self._exchange.create_limit_order(side, amount, price)
