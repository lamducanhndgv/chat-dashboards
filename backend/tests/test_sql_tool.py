import sqlite3

import pytest

from backend.sql_tool import SqlError, execute_readonly, get_schema_text


def order_count(path) -> int:
    conn = sqlite3.connect(path)
    try:
        return conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    finally:
        conn.close()


def test_select_returns_rows(shop_db):
    result = execute_readonly(shop_db, "SELECT id, name FROM categories ORDER BY id")
    assert result.columns == ["id", "name"]
    assert result.rows
    assert set(result.rows[0]) == {"id", "name"}
    assert result.truncated is False


def test_cap_truncates(shop_db):
    result = execute_readonly(shop_db, "SELECT * FROM orders", max_rows=10)
    assert len(result.rows) == 10
    assert result.truncated is True


def test_trailing_semicolon_allowed(shop_db):
    assert execute_readonly(shop_db, "  SELECT 1 AS x ;  \n").rows == [{"x": 1}]


def test_with_cte_allowed(shop_db):
    result = execute_readonly(shop_db, "WITH t AS (SELECT 1 AS x) SELECT x FROM t")
    assert result.rows == [{"x": 1}]


def test_leading_comments_allowed(shop_db):
    sql = "-- hi\n/* block */ select 1 AS x"
    assert execute_readonly(shop_db, sql).rows == [{"x": 1}]


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM orders",
        "SELECT 1; DELETE FROM orders",
        "SELECT 1; -- x\nDELETE FROM orders",
        "SELECT '--'; DELETE FROM orders",
        "/* SELECT */ DELETE FROM orders",
        "-- SELECT\nDELETE FROM orders",
        "ATTACH DATABASE ':memory:' AS x",
        "PRAGMA query_only=OFF",
        "PRAGMA journal_mode=DELETE",
        "INSERT INTO categories(name) VALUES ('x')",
        "DROP TABLE orders",
        "",
        "   ;  ",
    ],
)
def test_rejected_and_db_unchanged(shop_db, sql):
    before = order_count(shop_db)
    with pytest.raises(SqlError):
        execute_readonly(shop_db, sql)
    assert order_count(shop_db) == before


def test_write_inside_with_blocked_by_readonly_connection(shop_db):
    before = order_count(shop_db)
    with pytest.raises(SqlError):
        execute_readonly(shop_db, "WITH t AS (SELECT 1) DELETE FROM orders")
    assert order_count(shop_db) == before


def test_syntax_error_message(shop_db):
    with pytest.raises(SqlError, match="syntax error"):
        execute_readonly(shop_db, "SELEC 1")


def test_schema_text_lists_tables(shop_db):
    text = get_schema_text(shop_db)
    assert "CREATE TABLE orders" in text
    assert "order_items" in text
    assert "rows" in text


def test_duplicate_column_names_rejected(shop_db):
    with pytest.raises(SqlError, match=r"duplicate column names: name; alias them with AS"):
        execute_readonly(
            shop_db,
            "SELECT c.name, p.name FROM customers c, products p LIMIT 1",
        )


def test_query_timeout(shop_db):
    heavy = (
        "WITH RECURSIVE n(i) AS (SELECT 1 UNION ALL SELECT i+1 FROM n WHERE i < 2000) "
        "SELECT count(*) FROM n a, n b, n c"
    )
    with pytest.raises(SqlError, match="query timed out after"):
        execute_readonly(shop_db, heavy, timeout_s=0.05)
