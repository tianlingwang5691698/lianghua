from fastapi import APIRouter

from app.core.config import settings
from app.core.qmt_env_check import run_qmt_env_checks
from packages.broker.qmt import QmtBroker, QmtConfig

router = APIRouter(prefix="/qmt", tags=["qmt"])


@router.get("/status")
def qmt_status() -> dict[str, object]:
    configured = bool(settings.qmt_account_id and settings.qmt_client_path)
    env_checks = dict(run_qmt_env_checks(settings))
    return {
        "enabled": settings.qmt_enabled,
        "configured": configured,
        "account_id_set": bool(settings.qmt_account_id),
        "client_path_set": bool(settings.qmt_client_path),
        "live_trading_enabled": settings.live_trading_enabled,
        "market_data": {
            "enabled": settings.qmt_enabled and settings.market_data_provider == "qmt",
            "configured": configured,
            "connected": False,
            "status": "disabled" if not settings.qmt_enabled else "not_connected",
        },
        "environment": env_checks,
    }


@router.get("/checklist")
def qmt_checklist() -> list[dict[str, object]]:
    env_checks = dict(run_qmt_env_checks(settings))
    return [
        {
            "key": "windows",
            "label": "Windows / QMT 环境",
            "ready": env_checks.get("OS", "").startswith("Windows"),
            "detail": env_checks.get("OS_NOTE", "unknown"),
        },
        {
            "key": "client_path",
            "label": "QMT 客户端路径",
            "ready": env_checks.get("QMT_CLIENT_PATH") == "exists",
            "detail": env_checks.get("QMT_CLIENT_PATH", "missing"),
        },
        {
            "key": "account",
            "label": "QMT 账号",
            "ready": env_checks.get("QMT_ACCOUNT_ID") == "set",
            "detail": env_checks.get("QMT_ACCOUNT_ID", "missing"),
        },
        {
            "key": "xtquant",
            "label": "xtquant Python 包",
            "ready": env_checks.get("XTQUANT") == "installed",
            "detail": env_checks.get("XTQUANT", "missing"),
        },
        {
            "key": "simulation_guard",
            "label": "实盘执行关闭",
            "ready": not settings.live_trading_enabled,
            "detail": "LIVE_ORDER_EXECUTION=disabled_by_project_rule",
        },
    ]


@router.get("/account")
def qmt_account() -> dict[str, object]:
    broker = QmtBroker(
        QmtConfig(
            account_id=settings.qmt_account_id,
            client_path=settings.qmt_client_path,
            enabled=settings.qmt_enabled,
        )
    )
    snapshot = broker.query_account()
    return {
        "account_id_set": bool(settings.qmt_account_id),
        "client_path_set": bool(settings.qmt_client_path),
        "connected": snapshot.connected,
        "status": snapshot.status,
        "cash": snapshot.cash,
        "market_value": snapshot.market_value,
        "total_assets": snapshot.total_assets,
        "frozen_cash": snapshot.frozen_cash,
        "message": snapshot.message,
    }


@router.get("/positions")
def qmt_positions() -> dict[str, object]:
    broker = QmtBroker(
        QmtConfig(
            account_id=settings.qmt_account_id,
            client_path=settings.qmt_client_path,
            enabled=settings.qmt_enabled,
        )
    )
    snapshot = broker.query_positions()
    return {
        "connected": snapshot.connected,
        "status": snapshot.status,
        "positions": [
            {
                "symbol": position.symbol,
                "quantity": position.quantity,
                "available": position.available,
                "avg_cost": position.avg_cost,
                "last_price": position.last_price,
                "market_value": position.market_value,
                "unrealized_pnl": position.unrealized_pnl,
            }
            for position in snapshot.positions
        ],
        "message": snapshot.message,
    }


@router.get("/orders")
def qmt_orders() -> dict[str, object]:
    broker = QmtBroker(
        QmtConfig(
            account_id=settings.qmt_account_id,
            client_path=settings.qmt_client_path,
            enabled=settings.qmt_enabled,
        )
    )
    snapshot = broker.query_orders()
    return {
        "connected": snapshot.connected,
        "status": snapshot.status,
        "orders": [
            {
                "order_id": order.order_id,
                "symbol": order.symbol,
                "side": order.side,
                "quantity": order.quantity,
                "price": order.price,
                "filled_quantity": order.filled_quantity,
                "status": order.status,
                "reason": order.reason,
            }
            for order in snapshot.orders
        ],
        "message": snapshot.message,
    }
