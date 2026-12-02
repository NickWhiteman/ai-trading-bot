"""ORM-модели."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AgentDecisionRecord(Base):
    """Журнал решений агента и результатов их исполнения."""

    __tablename__ = "agent_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    symbol: Mapped[str] = mapped_column(String(32))

    action: Mapped[str] = mapped_column(String(8))
    order_type: Mapped[str] = mapped_column(String(8))
    amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    limit_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    reasoning: Mapped[str] = mapped_column(Text, default="")
    decision_raw: Mapped[str] = mapped_column(Text, default="")

    approved: Mapped[bool] = mapped_column(default=False)
    reject_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    executed: Mapped[bool] = mapped_column(default=False)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    order_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    order_side: Mapped[str | None] = mapped_column(String(8), nullable=True)
    order_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    order_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    order_amount: Mapped[float | None] = mapped_column(Float, nullable=True)
    order_cost: Mapped[float | None] = mapped_column(Float, nullable=True)


class PositionRecord(Base):
    """Текущая позиция агента по символу (ведём сами по исполненным ордерам)."""

    __tablename__ = "positions"

    symbol: Mapped[str] = mapped_column(String(32), primary_key=True)
    amount: Mapped[float] = mapped_column(Float, default=0.0)
    avg_entry_price: Mapped[float] = mapped_column(Float, default=0.0)
    realised_pnl: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )
