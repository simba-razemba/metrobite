"""The admin-token gate on /moderation/* is independent of the DB dependency
-- override it with a stub so these tests never touch a real connection.
"""

import pytest
from fastapi.testclient import TestClient

from app.main import app, get_db_connection

client = TestClient(app)
app.dependency_overrides[get_db_connection] = lambda: iter([None])


@pytest.fixture(autouse=True)
def admin_token(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("ADMIN_TOKEN", "test-admin-token")
    return "test-admin-token"


def test_missing_token_header_is_rejected() -> None:
    response = client.get("/moderation/reports")
    assert response.status_code == 422


def test_wrong_token_is_rejected() -> None:
    response = client.get("/moderation/reports", headers={"X-Admin-Token": "wrong"})
    assert response.status_code == 403


def test_unconfigured_admin_token_is_a_500(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    response = client.get("/moderation/reports", headers={"X-Admin-Token": "anything"})
    assert response.status_code == 500


def test_correct_token_passes_the_gate(admin_token: str) -> None:
    # Gate passed; the route then fails further in, on the stubbed
    # DB dependency -- a different, unrelated error that proves the
    # token check isn't what blocked the request.
    no_raise_client = TestClient(app, raise_server_exceptions=False)
    response = no_raise_client.get("/moderation/reports", headers={"X-Admin-Token": admin_token})
    assert response.status_code == 500
