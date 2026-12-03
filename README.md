# Self-service dashboard

Chat with an agent to build a dashboard of charts and tables over a sample shop database.

- `backend/`: Python Strands agent, FastAPI on :8000 (AG-UI at `/agent`, REST at `/api`)
- `frontend/`: Next.js + CopilotKit on :3000
- `shared/a2ui-catalog.json`: A2UI component catalog used by both sides

## Prerequisites

- Python 3.14+ and [uv](https://docs.astral.sh/uv/)
- Node.js 20+ and npm
- An Anthropic API key

## Setup and run

Backend:

```bash
cp backend/.env.example backend/.env   # then set ANTHROPIC_API_KEY
cd backend
uv sync
uv run python -m backend.seed          # creates backend/data/shop.db
uv run backend                         # http://localhost:8000
```

Frontend (second terminal):

```bash
cd frontend
npm i
npm run dev                            # http://localhost:3000
```

### Configuration

`backend/.env`:

- `ANTHROPIC_API_KEY` (required)
- `CLAUDE_MODEL` (default `claude-sonnet-5-5`)
- `DATA_DIR` (optional, default `backend/data`)

`frontend/.env.local` (optional):

- `AGENT_URL` (default `http://localhost:8000/agent`)
- `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`)

### Troubleshooting

`npm run dev` can hit the Linux inotify watch limit (ENOSPC / "too many open files" from the watcher). Either run `WATCHPACK_POLLING=true npm run dev`, or raise the limit, e.g. `sudo sysctl fs.inotify.max_user_watches=524288`.

## Example prompts

Create a dashboard from the list page, open it, then try:

- "column chart of orders per day this week"
- "top 10 customers by spend this month as a table"
- "make the first chart a line chart"
- "remove the table"

## Architecture

The agent has tools to inspect the schema, run read-only SQL (`run_sql`), and manage widgets (`render_widget`, `list_widgets`, `remove_widget`). When it calls `render_widget`, a separate Claude "designer" call designs the A2UI component tree, using data bindings only (it never sees or writes data values). Code then builds the `a2ui_operations` with the exact rows returned by the query. The widget is stored in `app.db`. The frontend loads widgets over REST and renders them in a grid with `@copilotkit/a2ui-renderer`.

Chat history is persisted by CopilotKit's `SqliteAgentRunner` (in `frontend/data/threads.db`), keyed by dashboard id, which is used as the thread id.

**Data fidelity:** numbers shown in widgets come straight from the SQL result, not from the model's text, so they match a manual `sqlite3` query.

**Snapshots:** a widget is a snapshot of the data at the time it was created or updated. Reopening a dashboard never re-queries the database.

## Tests

```bash
cd backend && uv run pytest -q
cd frontend && npm test && npm run build
```

## Data files and reset

- `backend/data/shop.db`: seeded sample shop data
- `backend/data/app.db`: dashboards and widgets
- `frontend/data/threads.db`: chat history

To reset, stop both servers, delete the `.db` files (and any `-wal`/`-shm` sidecars, e.g. `rm backend/data/*.db* frontend/data/*.db*`), and re-run `uv run python -m backend.seed` in `backend/`. The app databases are recreated on next start.
