#!/bin/sh
# Every stage in order: corpus, dev fitting, test run, diagnosis, README tables.
set -e
uv run python scripts/make_corpus.py
uv run python scripts/fit_dev.py
uv run python scripts/run_test.py
uv run python scripts/diagnose.py
uv run python scripts/make_tables.py
