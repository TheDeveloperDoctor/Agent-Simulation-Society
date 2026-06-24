# Agent Simulation Society — single entry point for dev, sim, eval, packaging.
# Uses `uv` for all Python env/dependency management. Usage: `make help`
.DEFAULT_GOAL := help
SHELL := /bin/bash

UV     ?= uv
RUN    := $(UV) run
CONFIG ?= configs/negotiation_4.yaml

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

.PHONY: install
install: ## Sync the venv with the package + dev tooling (uv)
	$(UV) sync --extra dev

.PHONY: install-all
install-all: ## Sync with every LLM backend + analysis extra
	$(UV) sync --extra dev --extra all --extra analysis

.PHONY: run
run: ## Run a simulation: make run CONFIG=configs/werewolf_7.yaml
	$(RUN) python -m ass_sim run $(CONFIG)

.PHONY: dry-run
dry-run: ## Run fully offline with the deterministic policy backend (no API keys)
	$(RUN) python -m ass_sim run $(CONFIG) --backend policy

.PHONY: estimate
estimate: ## Pre-flight token/cost estimate for a config
	$(RUN) python -m ass_sim estimate $(CONFIG)

.PHONY: sweep
sweep: ## Run a config across seeds: make sweep CONFIG=... SEEDS="1 2 3"
	@for s in $${SEEDS:-1 2 3}; do $(RUN) python -m ass_sim run $(CONFIG) --seed $$s; done

.PHONY: lint
lint: ## ruff lint + format check
	$(RUN) ruff check src tests weave_app.py
	$(RUN) ruff format --check src tests weave_app.py

.PHONY: fmt
fmt: ## Auto-format with ruff
	$(RUN) ruff format src tests weave_app.py
	$(RUN) ruff check --fix src tests weave_app.py

.PHONY: type
type: ## mypy strict type-check
	$(RUN) mypy

.PHONY: test
test: ## Run the test suite
	$(RUN) pytest -q

.PHONY: ci
ci: no-langchain lint type test ## Full CI gate

.PHONY: no-langchain
no-langchain: ## Fail if any langchain/langgraph import exists (PRD §5)
	$(RUN) python ci/no_langchain_check.py

.PHONY: validate
validate: ## weaveflow validate the compiled tick graph
	$(RUN) weaveflow validate weave_app.py

.PHONY: package
package: ## Build a reproducible weave bundle from the tick graph
	$(RUN) weaveflow package weave_app.py -o ass-sim.weaveflow.zip

.PHONY: clean
clean: ## Remove caches and build artifacts
	rm -rf .mypy_cache .ruff_cache .pytest_cache build dist *.egg-info src/*.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
