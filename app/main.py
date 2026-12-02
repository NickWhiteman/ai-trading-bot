"""FastAPI-приложение: точки входа торгового агента."""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from typing import Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse

from app.agent import TradingAgent
from app.config import settings
from app.db import init_db
from app.exchange import ExchangeClient
from app.executor import OrderExecutor
from app.llm import LLMClient
from app.market_data import MarketDataService
from app.repository import decision_to_dict, list_decisions
from app.risk import RiskManager
from app.schemas import AccountSnapshot, CycleReport, LoopStatus, MarketSnapshot

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()

    exchange = ExchangeClient()
    try:
        await exchange.__aenter__()
        app.state.exchange_ok = True
    except Exception:  # noqa: BLE001 — сервер должен стартовать и без биржи
        logger.exception("Не удалось инициализировать биржу")
        app.state.exchange_ok = False
    app.state.exchange = exchange

    llm = LLMClient()
    await llm.__aenter__()
    app.state.llm = llm

    app.state.market_data = MarketDataService(exchange)
    app.state.agent = TradingAgent(
        exchange=exchange,
        market_data=app.state.market_data,
        llm=llm,
        risk=RiskManager(),
        executor=OrderExecutor(exchange),
    )

    yield

    await app.state.agent.stop_loop()
    await llm.__aexit__(None, None, None)
    await exchange.__aexit__(None, None, None)


app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)


def _exchange_ready(request: Request) -> ExchangeClient:
    if not getattr(request.app.state, "exchange_ok", False):
        raise HTTPException(status_code=503, detail="Биржа недоступна")
    return request.app.state.exchange


@app.get("/health")
async def health(request: Request) -> dict:
    return {
        "status": "ok",
        "app": settings.app_name,
        "symbol": settings.trading_symbol,
        "sandbox": settings.okx_sandbox,
        "exchange_ok": getattr(request.app.state, "exchange_ok", False),
        "llm_configured": settings.has_llm_credentials,
        "okx_credentials_configured": settings.has_okx_credentials,
    }


@app.get("/market-data", response_model=MarketSnapshot)
async def market_data(request: Request) -> MarketSnapshot:
    _exchange_ready(request)
    return await request.app.state.market_data.snapshot()


@app.get("/account", response_model=AccountSnapshot)
async def account(request: Request) -> AccountSnapshot:
    _exchange_ready(request)
    if not settings.has_okx_credentials:
        raise HTTPException(status_code=503, detail="API-ключи OKX не настроены")
    return await request.app.state.market_data.account()


@app.post("/agent/decide")
async def agent_decide(request: Request) -> dict:
    """Только решение LLM, без исполнения (dry-run)."""
    if not settings.has_llm_credentials:
        raise HTTPException(status_code=503, detail="LLM API key не настроен")
    decision, meta = await request.app.state.agent.decide_only()
    return {
        "decision": decision.model_dump(),
        "raw": meta["raw"],
        "context": meta["context"],
    }


@app.post("/agent/run")
async def agent_run(
    request: Request, mode: Literal["loop", "once"] = "loop"
) -> CycleReport | LoopStatus:
    """mode=loop — запустить автономный цикл; mode=once — один полный цикл."""
    if not settings.has_llm_credentials:
        raise HTTPException(status_code=503, detail="LLM API key не настроен")
    _exchange_ready(request)
    if not settings.has_okx_credentials:
        raise HTTPException(status_code=503, detail="API-ключи OKX не настроены")
    if mode == "once":
        return await request.app.state.agent.run_cycle(execute=True)
    return await request.app.state.agent.start_loop()


@app.post("/agent/stop", response_model=LoopStatus)
async def agent_stop(request: Request) -> LoopStatus:
    """Остановить автономный цикл."""
    return await request.app.state.agent.stop_loop()


@app.get("/agent/status", response_model=LoopStatus)
async def agent_status(request: Request) -> LoopStatus:
    """Состояние автономного цикла."""
    return request.app.state.agent.loop_status()


@app.get("/decisions")
async def decisions(limit: int = Query(default=50, ge=1, le=500), offset: int = Query(default=0, ge=0)) -> dict:
    records = list_decisions(limit=limit, offset=offset)
    return {"count": len(records), "items": [decision_to_dict(r) for r in records]}


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Необработанная ошибка: %s", exc)
    return JSONResponse(status_code=500, content={"detail": str(exc)})
