.PHONY: help dev test check migrate api backtest memory config paper-report acceptance

help:
	@echo "make dev       Start local development stack"
	@echo "make test      Run backend tests"
	@echo "make check     Run all checks"
	@echo "make migrate   Run database migrations"
	@echo "make api       Start API service"
	@echo "make backtest  Run sample backtest"
	@echo "make memory    Validate memory files"
	@echo "make config    Validate startup configuration"
	@echo "make paper-report Export paper report JSON"
	@echo "make acceptance Run local paper acceptance workflow"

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

backtest:
	./scripts/run_sample_backtest.sh

memory:
	./scripts/check_memory.sh

config:
	./scripts/check_config.sh

paper-report:
	./scripts/export_paper_report.sh

acceptance:
	./scripts/acceptance_local.sh
