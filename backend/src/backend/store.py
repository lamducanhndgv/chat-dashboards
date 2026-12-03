"""App database: dashboards, saved query results and widgets (SQLite).

One connection per call, foreign keys on. Every write bumps the dashboard's
``updated_at``.
"""

import json
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.sql_tool import QueryResult

_SCHEMA = """
CREATE TABLE IF NOT EXISTS dashboards (
    id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS query_results (
    id TEXT PRIMARY KEY,
    dashboard_id TEXT NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
    sql TEXT NOT NULL, columns_json TEXT NOT NULL, rows_json TEXT NOT NULL,
    truncated INTEGER NOT NULL, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS widgets (
    id TEXT PRIMARY KEY,
    dashboard_id TEXT NOT NULL REFERENCES dashboards(id) ON DELETE CASCADE,
    title TEXT NOT NULL, description TEXT NOT NULL, query_id TEXT NOT NULL,
    components_json TEXT NOT NULL, operations_json TEXT NOT NULL,
    position INTEGER NOT NULL, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);
"""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _connect(db: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(db)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: Path) -> None:
    with closing(_connect(path)) as conn, conn:
        conn.executescript(_SCHEMA)


def _touch(conn: sqlite3.Connection, dashboard_id: str, now: str) -> None:
    conn.execute("UPDATE dashboards SET updated_at=? WHERE id=?", (now, dashboard_id))


def _dashboard(conn: sqlite3.Connection, id: str) -> dict | None:
    row = conn.execute("SELECT * FROM dashboards WHERE id=?", (id,)).fetchone()
    return dict(row) if row else None


def create_dashboard(db: Path, title: str = "Untitled dashboard") -> dict:
    id, now = str(uuid.uuid4()), _now()
    with closing(_connect(db)) as conn, conn:
        conn.execute("INSERT INTO dashboards VALUES (?,?,?,?)", (id, title, now, now))
        return _dashboard(conn, id)  # type: ignore[return-value]


def ensure_dashboard(db: Path, id: str) -> dict:
    now = _now()
    with closing(_connect(db)) as conn, conn:
        conn.execute(
            "INSERT OR IGNORE INTO dashboards VALUES (?,?,?,?)",
            (id, "Untitled dashboard", now, now),
        )
        return _dashboard(conn, id)  # type: ignore[return-value]


def list_dashboards(db: Path) -> list[dict]:
    with closing(_connect(db)) as conn:
        rows = conn.execute("SELECT * FROM dashboards ORDER BY updated_at DESC").fetchall()
    return [dict(r) for r in rows]


def get_dashboard(db: Path, id: str) -> dict | None:
    with closing(_connect(db)) as conn:
        return _dashboard(conn, id)


def rename_dashboard(db: Path, id: str, title: str) -> dict | None:
    with closing(_connect(db)) as conn, conn:
        conn.execute("UPDATE dashboards SET title=?, updated_at=? WHERE id=?", (title, _now(), id))
        return _dashboard(conn, id)


def delete_dashboard(db: Path, id: str) -> bool:
    with closing(_connect(db)) as conn, conn:
        return conn.execute("DELETE FROM dashboards WHERE id=?", (id,)).rowcount > 0


def _json_safe(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return str(value)


def save_query(db: Path, dashboard_id: str, sql: str, result: QueryResult) -> str:
    id, now = f"q_{uuid.uuid4().hex[:8]}", _now()
    rows = [{k: _json_safe(v) for k, v in row.items()} for row in result.rows]
    with closing(_connect(db)) as conn, conn:
        conn.execute(
            "INSERT INTO query_results VALUES (?,?,?,?,?,?,?)",
            (id, dashboard_id, sql, json.dumps(result.columns), json.dumps(rows),
             int(result.truncated), now),
        )
        _touch(conn, dashboard_id, now)
    return id


def load_query(db: Path, dashboard_id: str, query_id: str) -> QueryResult | None:
    with closing(_connect(db)) as conn:
        row = conn.execute(
            "SELECT * FROM query_results WHERE id=? AND dashboard_id=?", (query_id, dashboard_id)
        ).fetchone()
    if not row:
        return None
    return QueryResult(
        columns=json.loads(row["columns_json"]),
        rows=json.loads(row["rows_json"]),
        truncated=bool(row["truncated"]),
    )


def _widget(row: sqlite3.Row) -> dict:
    d = dict(row)
    d["components"] = json.loads(d.pop("components_json"))
    d["operations"] = json.loads(d.pop("operations_json"))
    return d


def upsert_widget(
    db: Path,
    dashboard_id: str,
    widget_id: str,
    title: str,
    description: str,
    query_id: str,
    components: list[dict],
    operations: list[dict],
) -> dict:
    now = _now()
    with closing(_connect(db)) as conn, conn:
        existing = conn.execute(
            "SELECT 1 FROM widgets WHERE id=? AND dashboard_id=?", (widget_id, dashboard_id)
        ).fetchone()
        if not existing and conn.execute(
            "SELECT 1 FROM widgets WHERE id=?", (widget_id,)
        ).fetchone():
            raise ValueError(f"widget id {widget_id!r} already exists on another dashboard")
        if existing:
            conn.execute(
                "UPDATE widgets SET title=?, description=?, query_id=?, components_json=?, "
                "operations_json=?, updated_at=? WHERE id=? AND dashboard_id=?",
                (title, description, query_id, json.dumps(components), json.dumps(operations),
                 now, widget_id, dashboard_id),
            )
        else:
            position = conn.execute(
                "SELECT COALESCE(MAX(position), -1) + 1 FROM widgets WHERE dashboard_id=?",
                (dashboard_id,),
            ).fetchone()[0]
            conn.execute(
                "INSERT INTO widgets VALUES (?,?,?,?,?,?,?,?,?,?)",
                (widget_id, dashboard_id, title, description, query_id, json.dumps(components),
                 json.dumps(operations), position, now, now),
            )
        _touch(conn, dashboard_id, now)
        row = conn.execute("SELECT * FROM widgets WHERE id=?", (widget_id,)).fetchone()
    return _widget(row)


def list_widgets(db: Path, dashboard_id: str) -> list[dict]:
    with closing(_connect(db)) as conn:
        rows = conn.execute(
            "SELECT * FROM widgets WHERE dashboard_id=? ORDER BY position ASC", (dashboard_id,)
        ).fetchall()
    return [_widget(r) for r in rows]


def get_widget(db: Path, dashboard_id: str, widget_id: str) -> dict | None:
    with closing(_connect(db)) as conn:
        row = conn.execute(
            "SELECT * FROM widgets WHERE id=? AND dashboard_id=?", (widget_id, dashboard_id)
        ).fetchone()
    return _widget(row) if row else None


def delete_widget(db: Path, dashboard_id: str, widget_id: str) -> bool:
    with closing(_connect(db)) as conn, conn:
        deleted = conn.execute(
            "DELETE FROM widgets WHERE id=? AND dashboard_id=?", (widget_id, dashboard_id)
        ).rowcount > 0
        if deleted:
            _touch(conn, dashboard_id, _now())
    return deleted
