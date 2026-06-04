"""Pytest sabit donanımları (fixtures).

Her test, bellek-içi (in-memory) izole bir SQLite veri tabanıyla çalışır;
böylece testler birbirinden tamamen bağımsız ve hızlıdır.
"""

from __future__ import annotations

import os

# Uygulama içe aktarılmadan ÖNCE test ortamını sabitle.
os.environ.setdefault("ANIMSA_SECRET_KEY", "test-secret-key")
os.environ.setdefault("ANIMSA_DATABASE_URL", "sqlite://")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.database import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture()
def db_engine():
    """Her test için temiz, bellek-içi bir veri tabanı motoru."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,  # tek bağlantı -> aynı bellek-içi DB paylaşılır
    )
    Base.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture()
def client(db_engine):
    """get_db bağımlılığı test motoruna yönlendirilmiş bir TestClient."""
    testing_session = sessionmaker(bind=db_engine, autoflush=False, autocommit=False)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def auth_client(client):
    """Kayıtlı bir kullanıcı için Authorization başlığı ayarlanmış istemci."""
    email = "user@example.com"
    password = "supersecret123"
    register = client.post("/api/auth/register", json={"email": email, "password": password})
    assert register.status_code == 201, register.text
    token_resp = client.post(
        "/api/auth/token", data={"username": email, "password": password}
    )
    assert token_resp.status_code == 200, token_resp.text
    token = token_resp.json()["access_token"]
    client.headers.update({"Authorization": f"Bearer {token}"})
    return client


@pytest.fixture()
def deck_id(auth_client) -> int:
    """Testler için hazır bir deste oluşturur ve kimliğini döndürür."""
    resp = auth_client.post(
        "/api/decks", json={"name": "İngilizce Kelimeler", "description": "B2 seviyesi"}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]
