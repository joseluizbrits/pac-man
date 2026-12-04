.PHONY: install run debug test clean lint lint-strict package

CONFIG ?= config.json
PACKAGE_DIR = dist/pac-man

install:
	uv sync

run:
	uv run python pac-man.py $(CONFIG)

debug:
	uv run python -m pdb pac-man.py $(CONFIG)

test:
	uv run pytest

clean:
	uv run --no-project python scripts/clean.py

lint:
	uv run flake8 .
	uv run mypy . --warn-return-any --warn-unused-ignores --ignore-missing-imports --disallow-untyped-defs --check-untyped-defs

lint-strict:
	uv run flake8 .
	uv run mypy . --strict

package:
	uv run pyinstaller pac-man.spec --noconfirm --clean --distpath $(PACKAGE_DIR) --workpath build
