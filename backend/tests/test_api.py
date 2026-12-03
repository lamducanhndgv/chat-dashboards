import pytest
from fastapi.testclient import TestClient

from backend import store
from backend.main import create_app
from backend.settings import Settings


@pytest.fixture
def settings(tmp_path, shop_db):
    return Settings(
        anthropic_api_key="test",
        claude_model="claude-sonnet-5-5",
        data_dir=tmp_path,
        shop_db=shop_db,
        app_db=tmp_path / "app.db",
        catalog_path=__import__("pathlib").Path(__file__).resolve().parents[2]
        / "shared"
        / "a2ui-catalog.json",
    )


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings))


def test_dashboard_crud_flow(client):
    assert client.get("/api/dashboards").json() == []
    r = client.post("/api/dashboards", json={"title": "Sales"})
    assert r.status_code == 201
    id = r.json()["id"]
    assert [d["id"] for d in client.get("/api/dashboards").json()] == [id]
    r = client.get(f"/api/dashboards/{id}")
    assert r.status_code == 200 and r.json()["title"] == "Sales"
    r = client.patch(f"/api/dashboards/{id}", json={"title": "Renamed"})
    assert r.status_code == 200 and r.json()["title"] == "Renamed"
    assert client.delete(f"/api/dashboards/{id}").status_code == 204
    assert client.get(f"/api/dashboards/{id}").status_code == 404


def test_create_without_body_title(client):
    r = client.post("/api/dashboards", json={})
    assert r.status_code == 201 and r.json()["title"]


def test_missing_dashboard_404(client):
    assert client.get("/api/dashboards/nope").status_code == 404
    assert client.patch("/api/dashboards/nope", json={"title": "x"}).status_code == 404
    assert client.delete("/api/dashboards/nope").status_code == 404
    assert client.get("/api/dashboards/nope/widgets").status_code == 404


def test_widgets_endpoint_returns_operations(client, settings):
    d = client.post("/api/dashboards", json={}).json()
    ops = [{"version": "v0.9", "createSurface": {"surfaceId": "w1"}}]
    store.upsert_widget(settings.app_db, d["id"], "w1", "T", "D", "q1", [{"id": "root"}], ops)
    widgets = client.get(f"/api/dashboards/{d['id']}/widgets").json()
    assert len(widgets) == 1
    assert widgets[0]["id"] == "w1" and widgets[0]["operations"] == ops
