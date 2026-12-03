from datetime import date

import pytest

from backend.seed import seed

TODAY = date(2026, 12, 3)


@pytest.fixture
def shop_db(tmp_path):
    path = tmp_path / "shop.db"
    seed(path, today=TODAY)
    return path
