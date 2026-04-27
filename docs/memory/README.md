# Project Memory

This directory is the project memory source of truth.

Before changing architecture, trading flow, broker behavior, risk rules, or data model, check these files first:

1. `decisions.md`
2. `rejected.md`
3. `changes.md`

Rules:

- Record only small, durable facts.
- Do not rewrite accepted decisions without a new superseding decision.
- Do not reintroduce rejected plans unless user explicitly approves.
- Every implementation step must have one git commit.
