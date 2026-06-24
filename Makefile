# Agent Simulation Society — single entry point for dev, sim, eval, packaging.
# Usage: `make help`
.DEFAULT_GOAL := help
SHELL := /bin/bash

PYTHON ?= python3
VENV   ?= .venv
BIN    := $(VENV)/bin
PY     := $(BIN)/python
PIP    := $(BIN)/pip

CONFIG ?= configs/negotiation_4.yaml

.PHONY: help
help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

$(VENV): ## Create the virtualenv
	$(PYTHON) -m venv $(VENV)

.PHONY: install
install: $(VENV) ## Install the package + dev tooling (editable)
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev]"

.PHONY: install-all
install-all: $(VENV) ## Install with every LLM backend extra
	$(PIP) install --upgrade pip
	$(PIP) install -e ".[dev,all]"

.PHONY: run
run: ## Run a simulation: make run CONFIG=configs/werewolf_7.yaml
	$(PY) -m ass_sim run $(CONFIG)

.PHONY: dry-run
dry-run: ## Run fully offline with the deterministic policy backend (no API keys)
	$(PY) -m ass_sim run $(CONFIG) --backend policy

.PHONY: estimate
estimate: ## Pre-flight token/cost estimate for a config
	$(PY) -m ass_sim estimate $(CONFIG)

.PHONY: sweep
sweep: ## Run a config across multiple seeds: make sweep CONFIG=... SEEDS="1 2 3"
	@for s in $${SEEDS:-1 2 3}; do $(PY) -m ass_sim run $(CONFIG) --seed $$s; done

.PHONY: lint
lint: ## ruff lint + format check
	$(BIN)/ruff check src tests
	$(BIN)/ruff format --check src tests

.PHONY: fmt
fmt: ## Auto-format with ruff
	$(BIN)/ruff format src tests
	$(BIN)/ruff check --fix src tests

.PHONY: type
type: ## mypy strict type-check
	$(BIN)/mypy

.PHONY: test
test: ## Run the test suite
	$(BIN)/pytest -q

.PHONY: ci
ci: no-langchain lint type test ## Full CI gate

.PHONY: no-langchain
no-langchain: ## Fail if any langchain/langgraph import exists (PRD §5)
	$(PY) ci/no_langchain_check.py

.PHONY: validate
validate: ## weaveflow validate the agents module
	$(BIN)/weaveflow validate ass_sim.orchestration.tick || true

.PHONY: package
package: ## Build a reproducible .weave.zip experiment bundle
	$(BIN)/weaveflow package ass_sim.orchestration.tick -o ass-sim.weave.zip || true

.PHONY: clean
clean: ## Remove caches and build artifacts
	rm -rf .mypy_cache .ruff_cache .pytest_cache build dist *.egg-info src/*.egg-info
	find . -type d -name __pycache__ -prune -exec rm -rf {} +
