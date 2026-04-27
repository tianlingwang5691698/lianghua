# Local Development

## Preferred Path

Use Docker when available:

```bash
./scripts/dev.sh
```

## Without Docker

Use SQLite for local verification only.

1. Init local database:

```bash
DATABASE_URL=sqlite:///./local-dev.db PYTHONPATH=.:apps/api python3 -m app.core.init_db
```

2. Start API on alternate port:

```bash
DATABASE_URL=sqlite:///./local-dev.db PYTHONPATH=.:apps/api python3 -m uvicorn app.main:app --port 8001
```

3. Start dashboard:

```bash
cd apps/web
API_BASE_URL=http://127.0.0.1:8001 npm run dev -- -p 3001
```

4. Verify:

```bash
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/health/db
open http://127.0.0.1:3001
```

5. Clean up:

```bash
rm -f local-dev.db
```

## Notes

- SQLite mode is only for local UI/API smoke testing.
- Normal database setup should use migrations.
- Do not use SQLite verification as live or QMT readiness evidence.
