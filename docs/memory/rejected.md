# Rejected Plans

No rejected plans yet.

Format:

```text
## R001: Title
Status: rejected
Date: YYYY-MM-DD
Reason: short reason
Do not: exact thing that must not be reintroduced
```

## R001: Enable QMT order execution before real adapter implementation
Status: rejected
Date: 2026-04-27
Reason: QMT adapter is currently a disabled stub and has no real broker connection, sync, or audit verification.
Do not: enable QMT order execution or expose live/QMT order buttons before real adapter implementation and explicit user approval.

## R002: Enable network market data by default
Status: rejected
Date: 2026-04-27
Reason: External data calls require credentials, rate-limit handling, deterministic tests, and failure handling.
Do not: make any market data provider perform network calls by default or expose provider tokens.
