"""Обёртка над ccxt для OKX (demo trading)."""
from __future__ import annotations

import logging
from typing import Any

import ccxt.async_support as ccxt

from app.config import settings

logger = logging.getLogger(__name__)


class ExchangeClient:
    """Асинхронный клиент OKX через ccxt.

    При OKX_SANDBOX=true включается demo trading (виртуальные деньги).
    """

    def __init__(self) -> None:
        self._exchange: ccxt.okx = ccxt.okx(
            {
                "apiKey": settings.okx_api_key,
                "secret": settings.okx_secret,
                "password": settings.okx_password,
                "enableRateLimit": True,
            }
        )

    async def __aenter__(self) -> "ExchangeClient":
        if settings.okx_sandbox:
            # В ccxt для OKX это включает demo trading (x-simulated-trading).
            self._exchange.set_sandbox_mode(True)
            logger.info("OKX sandbox/demo trading включён")
        await self._exchange.load_markets()
        market = self._exchange.market(settings.trading_symbol)
        logger.info(
            "Рынок загружен: %s | min amount=%s | precision=%s",
            settings.trading_symbol,
            market["limits"]["amount"]["min"],
            market["precision"]["amount"],
        )
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self._exchange.close()

    # ---------- Рыночные данные ----------

    async def fetch_ticker(self) -> dict[str, Any]:
        return await self._exchange.fetch_ticker(settings.trading_symbol)  # type: ignore[no-any-return]

    async def fetch_order_book(self, depth: int | None = None) -> dict[str, Any]:
        return await self._exchange.fetch_order_book(  # type: ignore[no-any-return]
            settings.trading_symbol, depth or settings.orderbook_depth
        )

    async def fetch_ohlcv(self, limit: int | None = None) -> list[list[float]]:
        return await self._exchange.fetch_ohlcv(  # type: ignore[no-any-return]
            settings.trading_symbol, settings.timeframe, limit=limit or settings.ohlcv_limit
        )

    # ---------- Аккаунт ----------

    async def fetch_balance(self) -> dict[str, Any]:
        return await self._exchange.fetch_balance()  # type: ignore[no-any-return]

    async def fetch_open_orders(self) -> list[dict[str, Any]]:
        return await self._exchange.fetch_open_orders(settings.trading_symbol)  # type: ignore[no-any-return]

    async def fetch_positions(self) -> list[dict[str, Any]]:
        """Позиции для деривативов; на spot может отсутствовать."""
        try:
            if hasattr(self._exchange, "fetch_positions"):
                return await self._exchange.fetch_positions(  # type: ignore[no-any-return]
                    [settings.trading_symbol]
                )
        except Exception as exc:  # noqa: BLE001 — метод может не поддерживаться биржей
            logger.debug("fetch_positions недоступен: %s", exc)
        return []

    # ---------- Торговля ----------

    async def create_market_order(self, side: str, amount: float) -> dict[str, Any]:
        return await self._exchange.create_order(  # type: ignore[no-any-return]
            settings.trading_symbol, "market", side, amount
        )

    async def create_limit_order(
        self, side: str, amount: float, price: float
    ) -> dict[str, Any]:
        return await self._exchange.create_order(  # type: ignore[no-any-return]
            settings.trading_symbol, "limit", side, amount, price
        )

    async def fetch_order(self, order_id: str) -> dict[str, Any]:
        return await self._exchange.fetch_order(order_id, settings.trading_symbol)  # type: ignore[no-any-return]

    async def amount_to_precision(self, amount: float) -> float:
        return self._exchange.amount_to_precision(settings.trading_symbol, amount)  # type: ignore[no-any-return]

    async def price_to_precision(self, price: float) -> float:
        return self._exchange.price_to_precision(settings.trading_symbol, price)  # type: ignore[no-any-return]
