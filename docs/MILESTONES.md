# Milestones

## paper-validation-mvp

Status: current

Base commit:

```text
d626061
```

Scope:

- Paper trading workflow is usable from API and dashboard.
- Paper run results persist with metrics and evaluation status.
- Audit events persist and are visible.
- Manual stop blocks sample paper runs.
- Local acceptance and report export exist.
- CI includes config checks, live/QMT guardrails, tests, audit, and build.

Not included:

- Real QMT connection.
- Real market data network access.
- Live order execution.
- Production deployment.

Hard rule:

```text
Do not implement live order execution without: 批准开始实盘实现
```

## paper-validation-plus

Status: planned

Scope:

- More sample strategies for comparison. Started with buy-and-hold.
- Batch paper runs across multiple symbols.
- Stronger evaluation metrics such as win rate, drawdown, and turnover.
- Paper report comparison by strategy and symbol.
- Better dashboard filters for runs and audit events.

Still excluded:

- Real QMT order execution.
- Live trading.
- Real market data network calls by default.

Entry rule:

```text
Keep TRADING_MODE=paper and run make check before every commit.
```
