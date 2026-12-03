import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_DIR.parent


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str
    claude_model: str
    data_dir: Path
    shop_db: Path
    app_db: Path
    catalog_path: Path


def get_settings(require_key: bool = True) -> Settings:
    load_dotenv(_BACKEND_DIR / ".env")
    api_key = os.environ.get("ANTHROPIC_API_KEY", "")
    if require_key and not api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set (add it to backend/.env or the environment)"
        )
    data_dir = Path(os.environ.get("DATA_DIR") or _BACKEND_DIR / "data")
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        anthropic_api_key=api_key,
        claude_model=os.environ.get("CLAUDE_MODEL") or "claude-sonnet-5-5",
        data_dir=data_dir,
        shop_db=data_dir / "shop.db",
        app_db=data_dir / "app.db",
        catalog_path=_REPO_ROOT / "shared" / "a2ui-catalog.json",
    )
