.PHONY: help dev panel panel-stop panel-status test check migrate api real-market-api backtest memory config guardrails qmt-env paper-report acceptance warm-market-cache warm-minute-cache seed-daily-plan-history strategy-optimize

help:
	@echo "make dev       Start local development stack"
	@echo "make panel     Start fixed trading panel services on 13001/18082"
	@echo "make panel-stop Stop fixed trading panel services"
	@echo "make panel-status Show fixed trading panel service status"
	@echo "make test      Run backend tests"
	@echo "make check     Run all checks, including frontend safety tests"
	@echo "make migrate   Run database migrations"
	@echo "make api       Start API service"
	@echo "make real-market-api Start API with AkShare market data"
	@echo "make backtest  Run sample backtest"
	@echo "make memory    Validate memory files"
	@echo "make config    Validate startup configuration"
	@echo "make guardrails Validate live-trading guardrails"
	@echo "make qmt-env   Check local QMT/xtquant environment"
	@echo "make paper-report Export paper report JSON"
	@echo "make acceptance Run local paper acceptance workflow"
	@echo "make warm-market-cache Warm local dashboard market cache; pass provider/period args through ARGS"
	@echo "make warm-minute-cache Warm all minute periods for dashboard symbols"
	@echo "make seed-daily-plan-history Seed local sample daily plan review data"
	@echo "make strategy-optimize Rank research-only strategy candidates"

dev:
	./scripts/dev.sh

panel:
	./scripts/trading_panel.sh restart

panel-stop:
	./scripts/trading_panel.sh stop

panel-status:
	./scripts/trading_panel.sh status

test:
	./scripts/test.sh

check:
	./scripts/check_all.sh

migrate:
	./scripts/migrate_db.sh

api:
	./scripts/run_api.sh

real-market-api:
	./scripts/run_real_market_api.sh

backtest:
	./scripts/run_sample_backtest.sh

memory:
	./scripts/check_memory.sh

config:
	./scripts/check_config.sh

guardrails:
	./scripts/check_guardrails.sh

qmt-env:
	./scripts/check_qmt_env.sh

paper-report:
	./scripts/export_paper_report.sh

acceptance:
	./scripts/acceptance_local.sh

warm-market-cache:
	./scripts/warm_market_cache.sh $(ARGS)

warm-minute-cache:
	./scripts/warm_minute_cache_daily.sh

seed-daily-plan-history:
	DATABASE_URL="sqlite:///$(PWD)/local-dev-18082.db" PYTHONPATH=.:apps/api python3 scripts/seed_daily_plan_history.py

strategy-optimize:
	PYTHONPATH=.:apps/api python3 strategy_optimizer/search_strategy_candidates.py
