# Phase 4 Deferred Items

Out-of-scope discoveries logged during plan execution.

## From 04-02 (Elo math)

- **`services/analyzer/uv.lock` generated as side effect** — Running `uv pip install -e '.[dev]'` in the analyzer venv produced a `uv.lock` file. The matchmaker service does NOT ship a `uv.lock` (checked; not present in `services/matchmaker/`) and the repo `.gitignore` does not currently cover `uv.lock`. Existing convention is to exclude it. Not committing in this plan to preserve scope (plan 04-02 touches only `src/elo.py` and `tests/unit/test_elo.py`). A dedicated chore plan should either (a) add `uv.lock` to `.gitignore`, or (b) adopt `uv.lock` as the project's source of truth and commit it across all services. Left as a local untracked artifact.
