.PHONY: help dev test check migrate api real-market-api backtest memory config guardrails qmt-env paper-report acceptance warm-market-cache

help:
	@echo "make dev       Start local development stack"
	@echo "make test      Run backend tests"
	@echo "make check     Run all checks"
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
	@echo "make warm-market-cache Warm local dashboard market cache"

dev:
	./scripts/dev.sh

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
	./scripts/warm_market_cache.sh
