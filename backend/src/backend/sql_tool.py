"""Read-only SQL execution against the shop database.

The real enforcement is a read-only SQLite connection plus ``PRAGMA query_only``;
the keyword/semicolon checks are defence in depth with friendlier errors.
"""

import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Any

_ALLOWED_FIRST_KEYWORDS = {"SELECT", "WITH"}


class SqlError(Exception):
    """Raised when a statement is rejected or fails to execute."""


@dataclass
class QueryResult:
    columns: list[str]
    rows: list[dict[str, Any]]
    truncated: bool


def _strip_comments(sql: str) -> str:
    """Remove SQL comments while leaving quoted strings/identifiers intact."""
    out: list[str] = []
    i, n = 0, len(sql)
    closers = {"'": "'", '"': '"', "`": "`", "[": "]"}
    while i < n:
        ch = sql[i]
        if ch in closers:
            end = sql.find(closers[ch], i + 1)
            while ch != "[" and end != -1 and sql[end + 1 : end + 2] == closers[ch]:
                end = sql.find(closers[ch], end + 2)  # doubled quote escape
            end = n - 1 if end == -1 else end
            out.append(sql[i : end + 1])
            i = end + 1
        elif sql.startswith("--", i):
            end = sql.find("\n", i)
            i = n if end == -1 else end
            out.append(" ")
        elif sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            i = n if end == -1 else end + 2
            out.append(" ")
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _validate(sql: str) -> str:
    cleaned = _strip_comments(sql).strip()
    while cleaned.endswith(";"):
        cleaned = cleaned[:-1].rstrip()
    if not cleaned:
        raise SqlError("Empty SQL statement")
    if ";" in cleaned:
        raise SqlError("Only a single SQL statement is allowed")
    words = cleaned.split(None, 1)[0].upper()
    keyword = "".join(c for c in words if c.isalpha())
    if keyword not in _ALLOWED_FIRST_KEYWORDS:
        raise SqlError(
            f"syntax error: only SELECT or WITH statements are allowed, got {keyword or words!r}"
        )
    return cleaned


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    return conn


def execute_readonly(
    db_path: Path, sql: str, max_rows: int = 500, timeout_s: float = 10.0
) -> QueryResult:
    statement = _validate(sql)
    try:
        with closing(_connect(db_path)) as conn:
            deadline = time.monotonic() + timeout_s
            # Returning non-zero aborts the running statement.
            conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            cursor = conn.execute(statement)
            columns = [d[0] for d in cursor.description or []]
            fetched = cursor.fetchmany(max_rows + 1)
    except sqlite3.OperationalError as e:
        if "interrupted" in str(e):
            raise SqlError(f"query timed out after {timeout_s:g}s; simplify it") from e
        raise SqlError(str(e)) from e
    except sqlite3.Error as e:
        raise SqlError(str(e)) from e
    if len(set(columns)) != len(columns):
        dupes = sorted({c for c in columns if columns.count(c) > 1})
        raise SqlError(f"duplicate column names: {', '.join(dupes)}; alias them with AS")
    truncated = len(fetched) > max_rows
    rows = [dict(zip(columns, row)) for row in fetched[:max_rows]]
    return QueryResult(columns=columns, rows=rows, truncated=truncated)


def get_schema_text(db_path: Path) -> str:
    try:
        with closing(_connect(db_path)) as conn:
            tables = conn.execute(
                "SELECT name, sql FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            ).fetchall()
            parts = []
            for name, ddl in tables:
                count = conn.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0]
                parts.append(f"{ddl};\n-- {name}: {count} rows")
    except sqlite3.Error as e:
        raise SqlError(str(e)) from e
    return "\n\n".join(parts)
