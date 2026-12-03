import sqlite3
from datetime import date, timedelta

from backend.seed import seed

TODAY = date(2026, 12, 3)


def _query(path, sql):
    with sqlite3.connect(path) as conn:
        return conn.execute(sql).fetchall()


def test_seed_creates_tables(shop_db):
    rows = _query(shop_db, "SELECT name FROM sqlite_master WHERE type='table'")
    names = {r[0] for r in rows}
    assert {"categories", "products", "customers", "orders", "order_items"} <= names


def test_orders_cover_current_week(shop_db):
    monday = TODAY - timedelta(days=TODAY.weekday())
    day = monday
    while day <= TODAY:
        (count,) = _query(
            shop_db,
            f"SELECT COUNT(*) FROM orders WHERE date(created_at) = '{day.isoformat()}'",
        )[0]
        assert count >= 1, day
        day += timedelta(days=1)


def test_totals_match_items(shop_db):
    (bad,) = _query(
        shop_db,
        """SELECT COUNT(*) FROM orders o WHERE ABS(o.total -
           (SELECT SUM(quantity*unit_price) FROM order_items WHERE order_id=o.id)) > 0.01""",
    )[0]
    assert bad == 0


def test_deterministic(tmp_path):
    a, b = tmp_path / "a.db", tmp_path / "b.db"
    seed(a, today=TODAY)
    seed(b, today=TODAY)
    sql = "SELECT SUM(total) FROM orders"
    assert _query(a, sql) == _query(b, sql)
