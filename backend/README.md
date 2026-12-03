# Backend

Strands agent served by FastAPI on :8000 (AG-UI at `/agent`, REST at `/api`).

```bash
cp .env.example .env                  # set ANTHROPIC_API_KEY (CLAUDE_MODEL, DATA_DIR optional)
uv sync
uv run python -m backend.seed         # data/shop.db
uv run backend                        # start server
uv run pytest -q                      # tests
```

Data lives in `data/` (`shop.db` sample data, `app.db` dashboards and widgets). See the [root README](../README.md) for the full setup, architecture and reset instructions.
