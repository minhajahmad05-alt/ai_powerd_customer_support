import pytest

from app.core import security
from app.core.config import settings


@pytest.fixture()
def production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "api_key", "s3cret")


def test_dev_mode_ignores_the_key(client, monkeypatch):
    monkeypatch.setattr(settings, "api_key", "s3cret")  # set, but app_env is dev

    assert client.get("/tickets").status_code == 200


def test_production_rejects_a_missing_key(client, production):
    assert client.get("/tickets").status_code == 401


def test_production_rejects_a_wrong_key(client, production):
    assert client.get("/tickets", headers={"X-API-Key": "nope"}).status_code == 401


def test_production_accepts_the_right_key(client, production):
    assert client.get("/tickets", headers={"X-API-Key": "s3cret"}).status_code == 200


def test_production_with_no_key_configured_rejects_everything(client, monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "api_key", "")

    assert client.get("/tickets", headers={"X-API-Key": ""}).status_code == 401


@pytest.mark.parametrize(
    "method, path, body",
    [
        ("get", "/customers", None),
        ("get", "/tickets", None),
        ("get", "/kb/search?q=refund", None),
        ("get", "/customers/1/memories/search?q=refund", None),
        ("post", "/tickets/1/draft", None),
        ("post", "/tickets/1/approve", {"final_reply": "x"}),
    ],
)
def test_every_data_route_is_protected(client, production, method, path, body):
    assert client.request(method, path, json=body).status_code == 401


def test_health_and_root_stay_open(client, production):
    assert client.get("/health").status_code == 200
    assert client.get("/").status_code == 200


def test_production_without_a_key_refuses_to_start(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "api_key", "")

    with pytest.raises(RuntimeError, match="API_KEY"):
        security.validate_production_config()


def test_production_with_a_key_starts(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "api_key", "s3cret")

    security.validate_production_config()