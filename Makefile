.DEFAULT_GOAL := help
PY ?= python3

help: ## Show this help
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*## "}; {printf "  %-14s %s\n", $$1, $$2}'

test: ## Run every concept's tests (stdlib unittest, nothing to install)
	$(PY) -m unittest discover -v

lint: ## ruff check + format check (needs ruff: pip install ruff)
	@command -v ruff >/dev/null 2>&1 || { echo "ruff is not installed. Try: pip install ruff  (or pipx install ruff)"; exit 1; }
	ruff check .
	ruff format --check .

format: ## Reformat with ruff
	ruff format .

new: ## Scaffold a concept, e.g. make new NAME=patterns/strategy
	@$(PY) tools/new_concept.py $(NAME)

catalog: ## Regenerate the catalog table in README.md
	@$(PY) tools/catalog.py

catalog-check: ## Fail if the README.md catalog is stale (CI runs this)
	@$(PY) tools/catalog.py --check

check: test catalog-check lint ## Everything CI runs

.PHONY: help test lint format new catalog catalog-check check
