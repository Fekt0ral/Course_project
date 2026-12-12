import json
import secrets
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError, OperationalError

loan = json.loads(Path("service/loan.json").read_text())
password = secrets.token_hex(16)


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    url = f"sqlite:///{tmp_path / 'test.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("API_USERNAME", "admin")
    monkeypatch.setenv("API_PASSWORD", password)
    monkeypatch.setenv("JWT_SECRET", secrets.token_hex(32))

    from service import database
    from service.main import app

    engine = create_engine(url)
    monkeypatch.setattr(database, "engine", engine)
    config = Config("alembic.ini")
    try:
        command.upgrade(config, "head")
        with TestClient(app) as api:
            yield api
        command.downgrade(config, "base")
    finally:
        engine.dispose()


def test_info(client: TestClient) -> None:
    response = client.get("/info")
    assert response.status_code == 200
    assert response.json()["model"] == "CatBoost"
    assert client.get("/health").json() == {"status": "ok"}


def test_validation(client: TestClient) -> None:
    for fields in [
        {"term": "60 months"},
        {"annual_inc": 0},
        {"annual_inc": True},
        {"open_acc": 2.5},
        {"pct_tl_nvr_dlq": 130},
        {"percent_bc_gt_75": 101},
        {"target": 1},
        {"earliest_cr_line": "2020-01-01"},
    ]:
        assert client.post("/forward", json=loan | fields).status_code == 422
    assert client.get("/history?min_risk=0.8&max_risk=0.2").status_code == 400
    assert client.get("/history?limit=0").status_code == 422


def test_auth(client: TestClient) -> None:
    assert client.delete("/history").status_code == 401
    assert client.delete("/history", headers={"Authorization": "Bearer invalid"}).status_code == 401
    assert client.post("/token", data={"username": "admin", "password": "wrong"}).status_code == 401


def test_changed_username(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    token = client.post("/token", data={"username": "admin", "password": password}).json()
    monkeypatch.setattr("service.auth.username", "new_admin")
    headers = {"Authorization": "Bearer " + token["access_token"]}
    assert client.delete("/history", headers=headers).status_code == 403


def test_forward(client: TestClient) -> None:
    response = client.post("/forward", json=loan)
    assert response.status_code == 201
    first = response.json()
    assert first["probability"] == pytest.approx(0.10145220127547502)
    assert first["model"].startswith("CatBoost:")
    assert client.get("/history").json() == [first]


def test_pagination(client: TestClient) -> None:
    first = client.post("/forward", json=loan).json()
    second = client.post("/forward", json=loan | {"loan_amnt": 12000}).json()
    assert second["probability"] != first["probability"]
    assert client.get("/history?limit=1").json() == [second]
    assert client.get("/history?offset=1").json() == [first]


def test_filter(client: TestClient) -> None:
    first = client.post("/forward", json=loan).json()
    risk = first["probability"]
    assert client.get(f"/history?min_risk={risk}&max_risk={risk}").json() == [first]
    assert client.get("/history?min_risk=1").json() == []


def test_delete(client: TestClient) -> None:
    for _ in range(2):
        assert client.post("/forward", json=loan).status_code == 201
    token = client.post("/token", data={"username": "admin", "password": password}).json()
    headers = {"Authorization": "Bearer " + token["access_token"]}
    assert client.delete("/history", headers=headers).json() == {"deleted": 2}
    assert client.get("/history").json() == []


def test_database_constraint(client: TestClient) -> None:
    from service.database import Record, engine

    with engine.begin() as connection, pytest.raises(IntegrityError):
        connection.execute(Record.__table__.insert().values(probability=1.1))


def test_database_unavailable(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    def unavailable(*args, **kwargs):
        raise OperationalError("query", {}, Exception("offline"))

    token = client.post("/token", data={"username": "admin", "password": password}).json()
    headers = {"Authorization": "Bearer " + token["access_token"]}
    with monkeypatch.context() as patch:
        patch.setattr("service.database.engine.connect", unavailable)
        assert client.get("/health").status_code == 503
        assert client.get("/history").status_code == 503
        assert client.post("/forward", json=loan).status_code == 503
        assert client.delete("/history", headers=headers).status_code == 503
