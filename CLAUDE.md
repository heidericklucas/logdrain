# Repository conventions

- This is a personal, public portfolio project by Lucas Vieira. All work is authored and
  published as his own. Do **not** add references to AI assistants, code generators, or
  "co-authored-by" trailers in commits, PRs, code comments, docs, or any other artifact.
- Commit as `Lucas Vieira <heidericklucas@gmail.com>` only.
- The Drain parser, masking, and EWMA detector are pure modules with no FastAPI/DB imports —
  keep them that way; they are the testable core.
- The seed corpus has a golden snapshot (`tests/test_golden.py`); if you change masking or the
  parser, update the snapshot deliberately, never silently.
- Tooling: `uv run pytest`, `uv run ruff check .`, `uv run mypy src` (strict). Tests use
  Testcontainers by default; set `LOGDRAIN_TEST_PG` (an `postgresql+asyncpg://…` URL) to run
  against an existing Postgres — that is how CI runs them.
