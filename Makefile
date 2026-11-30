.PHONY: test lint eval scan

test:
	uv run pytest -q

lint:
	uv run ruff check . && uv run mypy src

eval:
	uv run linktriage eval

scan:
	python3 scripts/confidential_scan.py --all
