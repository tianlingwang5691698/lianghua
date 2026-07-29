import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.audit import router as audit_router
from app.api.config import router as config_router
from app.api.daily_plan import router as daily_plan_router
from app.api.data import router as data_router
from app.api.health import router as health_router
from app.api.paper import router as paper_router
from app.api.qmt import router as qmt_router
from app.api.research import router as research_router
from app.api.risk import router as risk_router
from app.api.signals import router as signals_router
from app.api.sector_tracker import router as sector_tracker_router
from app.core.config import settings
from app.services.paper_auto_trader import paper_auto_trader
from app.services.sector_refresh_scheduler import SectorRefreshScheduler
from app.services.sector_quote_cache import sector_quote_cache

sector_refresh_scheduler = SectorRefreshScheduler()


@asynccontextmanager
async def lifespan(_: FastAPI):
    tasks = [
        asyncio.create_task(paper_auto_trader.run_forever()),
        asyncio.create_task(sector_quote_cache.run_forever()),
        asyncio.create_task(sector_refresh_scheduler.run_forever()),
    ]
    try:
        yield
    finally:
        for task in tasks:
            task.cancel()
        for task in tasks:
            try:
                await task
            except asyncio.CancelledError:
                pass


app = FastAPI(title="Quant Trading API", lifespan=lifespan)
app.include_router(health_router)
app.include_router(config_router)
app.include_router(audit_router)
app.include_router(daily_plan_router)
app.include_router(data_router)
app.include_router(paper_router)
app.include_router(qmt_router)
app.include_router(research_router)
app.include_router(risk_router)
app.include_router(signals_router)
app.include_router(sector_tracker_router)


@app.get("/")
def root() -> dict[str, str]:
    return {"service": "quant-trading-api", "mode": settings.trading_mode}
