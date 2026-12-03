import sqlite3

from backend import store
from backend.sql_tool import QueryResult


def _db(tmp_path):
    db = tmp_path / "app.db"
    store.init_db(db)
    return db


def _result():
    return QueryResult(columns=["a"], rows=[{"a": 1}, {"a": b"\x01\x02"}], truncated=False)


def test_dashboard_crud_round_trip(tmp_path):
    db = _db(tmp_path)
    d = store.create_dashboard(db, "Sales")
    assert store.get_dashboard(db, d["id"])["title"] == "Sales"
    assert store.rename_dashboard(db, d["id"], "Renamed")["title"] == "Renamed"
    assert store.rename_dashboard(db, "nope", "x") is None
    assert [x["id"] for x in store.list_dashboards(db)] == [d["id"]]
    assert store.delete_dashboard(db, d["id"]) is True
    assert store.get_dashboard(db, d["id"]) is None
    assert store.delete_dashboard(db, d["id"]) is False


def test_ensure_dashboard_creates_once(tmp_path):
    db = _db(tmp_path)
    a = store.ensure_dashboard(db, "t1")
    b = store.ensure_dashboard(db, "t1")
    assert a["id"] == b["id"] == "t1"
    assert len(store.list_dashboards(db)) == 1


def test_widget_round_trip_and_positions(tmp_path):
    db = _db(tmp_path)
    store.ensure_dashboard(db, "d")
    q = store.save_query(db, "d", "select 1", _result())
    comps = [{"id": "root", "component": "Text", "text": "x"}]
    ops = [{"version": "v0.9"}]
    w0 = store.upsert_widget(db, "d", "w1", "T", "D", q, comps, ops)
    w1 = store.upsert_widget(db, "d", "w2", "T2", "D2", q, comps, ops)
    assert (w0["position"], w1["position"]) == (0, 1)
    again = store.upsert_widget(db, "d", "w1", "T9", "D9", q, comps, [{"x": 1}])
    assert again["position"] == 0 and again["title"] == "T9"
    got = store.get_widget(db, "d", "w1")
    assert got["operations"] == [{"x": 1}] and got["components"] == comps
    assert "operations_json" not in got and "components_json" not in got
    assert [w["id"] for w in store.list_widgets(db, "d")] == ["w1", "w2"]
    assert store.delete_widget(db, "d", "w1") is True
    assert store.delete_widget(db, "d", "w1") is False
    assert store.get_widget(db, "d", "w1") is None


def test_save_query_serializes_bytes(tmp_path):
    db = _db(tmp_path)
    store.ensure_dashboard(db, "d")
    q = store.save_query(db, "d", "s", _result())
    loaded = store.load_query(db, "d", q)
    assert loaded.rows == [{"a": 1}, {"a": "0102"}]
    assert loaded.columns == ["a"] and loaded.truncated is False


def test_load_query_scoped(tmp_path):
    db = _db(tmp_path)
    store.ensure_dashboard(db, "A")
    store.ensure_dashboard(db, "B")
    q = store.save_query(db, "A", "s", _result())
    assert store.load_query(db, "A", q) is not None
    assert store.load_query(db, "B", q) is None


def test_delete_cascades_widgets(tmp_path):
    db = _db(tmp_path)
    store.ensure_dashboard(db, "d")
    q = store.save_query(db, "d", "s", _result())
    store.upsert_widget(db, "d", "w", "T", "D", q, [], [])
    store.delete_dashboard(db, "d")
    with sqlite3.connect(db) as c:
        assert c.execute("select count(*) from widgets").fetchone()[0] == 0


def test_updated_at_bumps_on_widget_write(tmp_path):
    db = _db(tmp_path)
    store.ensure_dashboard(db, "d")
    with sqlite3.connect(db) as c:
        c.execute("update dashboards set updated_at='2000-01-01T00:00:00+00:00'")
    q = store.save_query(db, "d", "s", _result())
    assert store.get_dashboard(db, "d")["updated_at"] > "2000"
    with sqlite3.connect(db) as c:
        c.execute("update dashboards set updated_at='2000-01-01T00:00:00+00:00'")
    store.upsert_widget(db, "d", "w", "T", "D", q, [], [])
    assert store.get_dashboard(db, "d")["updated_at"] > "2000"
    with sqlite3.connect(db) as c:
        c.execute("update dashboards set updated_at='2000-01-01T00:00:00+00:00'")
    store.delete_widget(db, "d", "w")
    assert store.get_dashboard(db, "d")["updated_at"] > "2000"


def test_upsert_widget_id_on_other_dashboard_raises_value_error(tmp_path):
    import pytest
    db = _db(tmp_path)
    store.ensure_dashboard(db, "A")
    store.ensure_dashboard(db, "B")
    q = store.save_query(db, "A", "s", _result())
    store.upsert_widget(db, "A", "w", "T", "D", q, [], [])
    with pytest.raises(ValueError, match="another dashboard"):
        store.upsert_widget(db, "B", "w", "T", "D", q, [], [])
    assert store.get_widget(db, "A", "w")["title"] == "T"
