# Market Data Guide

## Current Providers

### CSV

Status: active local provider.

```text
MARKET_DATA_PROVIDER=csv
MARKET_DATA_PATH=data/sample
```

Used by:

```text
sample backtest
sample paper trading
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
