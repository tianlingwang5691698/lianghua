# Milestones

## paper-validation-mvp

Status: current

Base commit:

```text
226641a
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
