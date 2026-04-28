# Market Data Guide

## Current Providers

## Target Route

```text
P1 QMT / xtquant: real-time primary source for QMT simulation and future live trading.
P2 Tushare Pro: research, daily bars, fundamentals, and backtest data.
P3 AkShare: free validation source and local cache fallback.
P4 JoinQuant / JQData: research and platform backtest reference.
```

Rules:

- Do not use AkShare as the production real-time trading source.
- Do not use Tushare as the primary low-latency order-time quote source.
- QMT real-time data remains disabled until QMT simulation integration starts.
- Provider tokens and account secrets must never be logged or exposed.

### CSV

Status: active local provider.

```text
MARKET_DATA_PROVIDER=csv
MARKET_DATA_PATH=data/sample
MARKET_DATA_CACHE_PATH=data/cache/market
```

Used by:

```text
sample backtest
sample paper trading
GET /data/bars
GET /data/symbols
```

### Tushare

Status: disabled stub.

```text
TUSHARE_ENABLED=false
TUSHARE_TOKEN=
```

Current behavior:

```text
No network calls.
No token required.
Returns empty data while disabled.
Raises NotImplementedError if enabled before implementation.
```

### AkShare

Status: optional historical provider, disabled by default.

```text
MARKET_DATA_PROVIDER=csv
AKSHARE_ENABLED=false
AKSHARE_ADJUST=
```

Use on Mac:

```bash
python3 -m pip install akshare
AKSHARE_ENABLED=true MARKET_DATA_PROVIDER=akshare
```

Run real-market API locally:

```bash
PYTHONPATH=apps/api MARKET_DATA_PROVIDER=akshare AKSHARE_ENABLED=true python3 -m uvicorn app.main:app --host 127.0.0.1 --port 18082
```

Current behavior:

```text
No network calls while disabled.
Imports akshare only after AKSHARE_ENABLED=true.
Maps stock_zh_a_hist daily rows into core Bar entities.
Trading panel shows REAL MARKET only when AkShare is enabled and installed.
Successful `/data/bars` responses are cached locally and reused when provider calls fail.
```

### QMT / xtquant

Status: disabled market data stub.

```text
MARKET_DATA_PROVIDER=qmt
QMT_ENABLED=false
QMT_ACCOUNT_ID=
QMT_CLIENT_PATH=
```

Current behavior:

```text
No QMT client calls.
No quote subscription.
Returns empty data while disabled.
Raises NotImplementedError if enabled before real adapter implementation.
Reserved as P1 real-time source for QMT simulation and future live trading.
```

## Rules

- Do not make market data adapters perform network calls by default.
- Do not log or expose provider tokens.
- Keep CSV provider as the default until real provider integration is tested.
- Real provider integration must have tests that mock external calls.

## Next Implementation Gate

Before enabling Tushare:

1. Add dependency intentionally.
2. Add mocked API tests.
3. Validate symbol/date mapping.
4. Add rate-limit and error handling.
5. Keep dashboard status read-only.
