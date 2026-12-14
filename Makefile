.PHONY: help install dev test lint format run banner clean

help:  ## Show this help
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-10s %s\n", $$1, $$2}'

install:  ## Install the app (CLI + GUI) into the current environment
	python3 -m pip install ".[gui]"

dev:  ## Editable install with dev tools
	python3 -m pip install -e ".[dev]"

test:  ## Run the unit tests
	python3 -m pytest

lint:  ## Static checks
	python3 -m ruff check src tests tools

format:  ## Auto-format
	python3 -m ruff format src tests tools

run:  ## Launch the GUI from the source tree
	PYTHONPATH=src python3 -m furycube_g1.gui

banner:  ## Regenerate docs/banner.png from the real GUI
	PYTHONPATH=src python3 tools/make_banner.py

clean:  ## Remove build artefacts
	rm -rf build dist *.egg-info .pytest_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
