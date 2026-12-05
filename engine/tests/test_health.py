import pytest
from fastapi.testclient import TestClient

from app import main


@pytest.mark.parametrize("db_up", [True, False])
def test_health_reports_ok_and_db_state(monkeypatch: pytest.MonkeyPatch, db_up: bool) -> None:
    monkeypatch.setattr(main, "database_is_reachable", lambda: db_up)

    response = TestClient(main.app).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": db_up}


def test_settings_never_expose_password_in_repr() -> None:
    from app.config import Settings

    settings = Settings(db_password="not-a-real-secret")

    assert "not-a-real-secret" not in repr(settings)
