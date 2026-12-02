"""Торговый агент: данные -> LLM -> риск -> исполнение -> журнал."""
from __future__ import annotations

import logging
import time
from datetime import datetime, timezone

from app.config import settings
from app.exchange import ExchangeClient
from app.executor import OrderExecutor
from app.llm import LLMClient
from app.market_data import MarketDataService
from app.models import AgentDecisionRecord
from app.repository import save_decision
from app.risk import MarketState, RiskManager
from app.schemas import AgentDecision, CycleReport

logger = logging.getLogger(__name__)


class TradingAgent:
    def __init__(
        self,
        exchange: ExchangeClient,
        market_data: MarketDataService,
        llm: LLMClient,
        risk: RiskManager,
        executor: OrderExecutor,
    ) -> None:
        self._exchange = exchange
        self._market_data = market_data
        self._llm = llm
        self._risk = risk
        self._executor = executor
        self._last_executed_at: float = 0.0

    async def decide_only(self) -> tuple[AgentDecision, dict]:
        """Только решение LLM без исполнения (режим dry-run)."""
        context = await self._market_data.build_agent_context()
        decision, raw = await self._llm.decide(context)
        return decision, {"context": context, "raw": raw}

    async def run_cycle(self, execute: bool = True) -> CycleReport:
        """Полный торговый цикл."""
        timestamp = datetime.now(timezone.utc)
        report = CycleReport(
            timestamp=timestamp,
            symbol=settings.trading_symbol,
            decision=None,
            market_snapshot={},
        )

        try:
            context = await self._market_data.build_agent_context()
            report.market_snapshot = context

            decision, raw = await self._llm.decide(context)
            report.decision = decision
            report.decision_raw = raw

            market = self._market_state_from_context(context)
            evaluation = self._risk.evaluate(decision, market)
            report.approved = evaluation.approved
            report.reject_reason = evaluation.reject_reason

            if execute and evaluation.approved and decision.action != "HOLD":
                cooldown_left = self._cooldown_left()
                if cooldown_left > 0:
                    report.approved = False
                    report.reject_reason = (
                        f"Cooldown: до следующей сделки {cooldown_left:.0f} сек"
                    )
                else:
                    try:
                        order = await self._executor.execute(decision, market)
                        report.executed = True
                        report.order = order
                        self._last_executed_at = time.monotonic()
                    except Exception as exc:  # noqa: BLE001 — фиксируем в отчёте
                        logger.exception("Ошибка исполнения ордера")
                        report.error = str(exc)

            self._persist(report)
            return report
        except Exception as exc:  # noqa: BLE001 — отчёт всегда должен вернуться
            logger.exception("Ошибка торгового цикла")
            report.error = str(exc)
            self._persist(report)
            return report

    def _cooldown_left(self) -> float:
        if self._last_executed_at == 0.0:
            return 0.0
        elapsed = time.monotonic() - self._last_executed_at
        return max(0.0, settings.agent_cooldown_seconds - elapsed)

    def _persist(self, report: CycleReport) -> None:
        try:
            record = self._record_from_report(report)
            save_decision(record)
        except Exception:  # noqa: BLE001
            logger.exception("Не удалось сохранить решение в БД")

    @staticmethod
    def _record_from_report(report: CycleReport) -> AgentDecisionRecord:
        decision = report.decision
        order = report.order or {}
        return AgentDecisionRecord(
            created_at=report.timestamp,
            symbol=report.symbol,
            action=decision.action if decision else "ERROR",
            order_type=decision.order_type if decision else "",
            amount=decision.amount if decision else None,
            limit_price=decision.limit_price if decision else None,
            confidence=decision.confidence if decision else None,
            reasoning=decision.reasoning if decision else "",
            decision_raw=report.decision_raw or "",
            approved=report.approved,
            reject_reason=report.reject_reason,
            executed=report.executed,
            error=report.error,
            order_id=str(order.get("id")) if order.get("id") else None,
            order_side=order.get("side"),
            order_status=order.get("status"),
            order_price=order.get("price") or order.get("average"),
            order_amount=order.get("amount") or order.get("filled"),
            order_cost=order.get("cost"),
        )

    @staticmethod
    def _market_state_from_context(context: dict) -> MarketState:
        ticker = context.get("ticker") or {}
        balances = context.get("balances") or {}
        base = settings.base_currency
        quote = settings.quote_currency

        def bal(currency: str, field: str) -> float:
            try:
                return float((balances.get(currency) or {}).get(field) or 0.0)
            except (TypeError, ValueError):
                return 0.0

        return MarketState(
            last_price=float(ticker.get("last") or 0.0),
            base_free=bal(base, "free"),
            base_total=bal(base, "total"),
            quote_free=bal(quote, "free"),
        )
