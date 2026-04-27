# CI Checks

GitHub Actions runs:

```bash
./scripts/check_all.sh
```

This includes:

```text
startup config check
live/QMT guardrail check
backend tests
memory file validation
frontend npm audit
frontend build
```

## Guardrails

The CI fails if:

- `LIVE_TRADING_ENABLED` does not default to `false`
- `QMT_ENABLED` does not default to `false`
- QMT adapter no longer rejects orders
- frontend/backend contains live or QMT order UI text

## Local Command

Run before every commit:

```bash
make check
```
