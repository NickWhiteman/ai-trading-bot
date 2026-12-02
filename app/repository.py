"""Репозиторий: сохранение и чтение решений агента."""
from __future__ import annotations

from typing import Any

from sqlalchemy import desc, select

from app.db import db_session
from app.models import AgentDecisionRecord


def save_decision(record: AgentDecisionRecord) -> AgentDecisionRecord:
    with db_session() as session:
        session.add(record)
        session.flush()
        session.refresh(record)
        return record


def list_decisions(limit: int = 50, offset: int = 0) -> list[AgentDecisionRecord]:
    with db_session() as session:
        stmt = select(AgentDecisionRecord).order_by(desc(AgentDecisionRecord.id)).limit(limit).offset(offset)
        return list(session.scalars(stmt))


def decision_to_dict(record: AgentDecisionRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "created_at": record.created_at.isoformat(),
        "symbol": record.symbol,
        "action": record.action,
        "order_type": record.order_type,
        "amount": record.amount,
        "limit_price": record.limit_price,
        "confidence": record.confidence,
        "reasoning": record.reasoning,
        "approved": record.approved,
        "reject_reason": record.reject_reason,
        "executed": record.executed,
        "error": record.error,
        "order_id": record.order_id,
        "order_side": record.order_side,
        "order_status": record.order_status,
        "order_price": record.order_price,
        "order_amount": record.order_amount,
        "order_cost": record.order_cost,
    }
