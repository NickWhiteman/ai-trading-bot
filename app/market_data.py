"""Сбор и подготовка рыночных данных для агента."""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.config import settings
from app.exchange import ExchangeClient
from app.schemas import AccountSnapshot, MarketSnapshot

logger = logging.getLogger(__name__)


class MarketDataService:
    def __init__(self, exchange: ExchangeClient) -> None:
        self._exchange = exchange

    async def snapshot(self) -> MarketSnapshot:
        ticker = await self._exchange.fetch_ticker()
        orderbook = await self._exchange.fetch_order_book()
        ohlcv = await self._exchange.fetch_ohlcv()
        return MarketSnapshot(
            symbol=settings.trading_symbol,
            timestamp=datetime.now(timezone.utc),
            ticker=ticker,
            orderbook=orderbook,
            ohlcv=ohlcv,
        )

    async def account(self) -> AccountSnapshot:
        balances = await self._exchange.fetch_balance()
        open_orders = await self._exchange.fetch_open_orders()
        positions = await self._exchange.fetch_positions()
        return AccountSnapshot(balances=balances, open_orders=open_orders, positions=positions)

    async def build_agent_context(self, position: dict | None = None) -> dict[str, Any]:
        """Компактный контекст для LLM-агента."""
        snapshot = await self.snapshot()
        account = await self.account()

        base = settings.base_currency
        quote = settings.quote_currency

        balances = account.balances or {}
        base_free = self._safe_float(balances, base, "free")
        base_total = self._safe_float(balances, base, "total")
        quote_free = self._safe_float(balances, quote, "free")
        quote_total = self._safe_float(balances, quote, "total")

        # Компактный стакан: топ-5 уровней
        orderbook = snapshot.orderbook or {}
        bids = [[level[0], level[1]] for level in (orderbook.get("bids") or [])[:5]]
        asks = [[level[0], level[1]] for level in (orderbook.get("asks") or [])[:5]]

        # Свечи: последние N в читаемом виде [ts, open, high, low, close, volume]
        ohlcv = snapshot.ohlcv or []
        candles = ohlcv[-30:] if len(ohlcv) > 30 else ohlcv

        context = {
            "symbol": settings.trading_symbol,
            "base_currency": base,
            "quote_currency": quote,
            "timestamp": snapshot.timestamp.isoformat(),
            "ticker": {
                "last": (snapshot.ticker or {}).get("last"),
                "bid": (snapshot.ticker or {}).get("bid"),
                "ask": (snapshot.ticker or {}).get("ask"),
                "change_24h_pct": (snapshot.ticker or {}).get("percentage"),
                "volume_24h": (snapshot.ticker or {}).get("baseVolume")
                or (snapshot.ticker or {}).get("quoteVolume"),
            },
            "orderbook_top5": {"bids": bids, "asks": asks},
            "ohlcv_timeframe": settings.timeframe,
            "ohlcv_last_candles": candles,
            "balances": {
                base: {"free": base_free, "total": base_total},
                quote: {"free": quote_free, "total": quote_total},
            },
            "open_orders_count": len(account.open_orders),
            "positions": [
                {
                    "symbol": p.get("symbol"),
                    "side": p.get("side"),
                    "contracts": p.get("contracts"),
                    "notional": p.get("notional"),
                    "unrealizedPnl": p.get("unrealizedPnl"),
                }
                for p in account.positions
            ],
        }
        if position:
            context["position"] = position
        return context

    @staticmethod
    def _safe_float(balances: dict[str, Any], currency: str, field: str) -> float:
        try:
            value = (balances.get(currency) or {}).get(field)
            return float(value or 0.0)
        except (TypeError, ValueError):
            return 0.0
