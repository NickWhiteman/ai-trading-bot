# ai-trading-bot

Бэкенд-приложение: LLM-агент получает рыночные данные с OKX через CCXT и совершает торговые операции (BUY/SELL/HOLD) на demo-счёте с целью извлечения доходности.

## Архитектура

```mermaid
flowchart LR
    A[FastAPI] --> B[MarketDataService]
    A --> C[TradingAgent]
    B --> D[CCXT OKX demo]
    C --> B
    C --> E[LLM]
    C --> F[RiskManager]
    F --> G[OrderExecutor]
    G --> D
    C --> H[(SQLite)]
```

Компоненты (пакет `app/`):

| Модуль | Назначение |
|---|---|
| `config.py` | Настройки из `.env` (pydantic-settings) |
| `exchange.py` | Обёртка над `ccxt.okx` (async, demo trading) |
| `market_data.py` | Сбор тикера, стакана, свечей, балансов и позиций |
| `prompts.py` / `llm.py` | Промпт и клиент LLM (OpenAI-совместимый API) |
| `risk.py` | Валидация решений: лимиты суммы, баланса, отклонения цены |
| `executor.py` | Исполнение market/limit ордеров |
| `agent.py` | Оркестрация цикла: данные → LLM → риск → исполнение → журнал |
| `db.py` / `models.py` / `repository.py` | SQLite-журнал решений и ордеров |
| `main.py` | FastAPI-роуты |

## Установка

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
```

## Настройка

Скопируйте `.env.example` в `.env` и заполните ключи:

```bash
cp .env.example .env
```

Ключевые переменные:

- `OKX_API_KEY`, `OKX_SECRET`, `OKX_PASSWORD` — ключи OKX (demo trading).
- `OKX_SANDBOX=true` — обязательно для виртуальных денег. Создайте demo-аккаунт на OKX и возьмите ключи из настроек demo trading.
- `TRADING_SYMBOL=BTC/USDT` — торговая пара.
- `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` — любой OpenAI-совместимый API.
- `MAX_ORDER_NOTIONAL`, `MAX_POSITION_NOTIONAL` и другие лимиты риск-менеджмента.

## Запуск

```bash
.venv/bin/uvicorn app.main:app --reload
```

## API

| Метод | Путь | Описание |
|---|---|---|
| GET | `/health` | Статус приложения и настроек |
| GET | `/market-data` | Тикер, стакан, свечи |
| GET | `/account` | Балансы, открытые ордера, позиции |
| POST | `/agent/decide` | Только решение LLM (dry-run, без сделки) |
| POST | `/agent/run` | Полный цикл с исполнением ордера |
| GET | `/decisions?limit=&offset=` | История решений агента |

Пример полного цикла:

```bash
curl -X POST http://127.0.0.1:8000/agent/run
```

## Безопасность

- Решения LLM проходят через `RiskManager` и отклоняются при нарушении лимитов.
- Demo trading (`OKX_SANDBOX=true`) — реальные деньги не используются.
- Между сделками действует cooldown (`AGENT_COOLDOWN_SECONDS`).
- Лимитные ордера проверяются на отклонение от рыночной цены.

## Тесты

```bash
.venv/bin/python -m pytest -q
```
