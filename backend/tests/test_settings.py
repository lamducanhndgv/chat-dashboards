import pytest

from backend.settings import get_settings


def test_defaults(monkeypatch, tmp_path):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    monkeypatch.delenv("CLAUDE_MODEL", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    s = get_settings()
    assert s.anthropic_api_key == "k"
    assert s.claude_model == "claude-sonnet-5-5"
    assert s.data_dir == tmp_path
    assert s.shop_db == tmp_path / "shop.db"
    assert s.app_db == tmp_path / "app.db"
    assert s.catalog_path.name == "a2ui-catalog.json"


def test_missing_key_raises(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr("backend.settings.load_dotenv", lambda *a, **k: None)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        get_settings()


def test_no_key_allowed_when_not_required(monkeypatch, tmp_path):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr("backend.settings.load_dotenv", lambda *a, **k: None)
    assert get_settings(require_key=False).anthropic_api_key == ""
