"""Kimlik doğrulama akışının entegrasyon testleri."""

from __future__ import annotations


def test_register_creates_user(client):
    resp = client.post(
        "/api/auth/register", json={"email": "new@example.com", "password": "password123"}
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == "new@example.com"
    assert "id" in body
    assert "hashed_password" not in body  # parola sızdırılmamalı


def test_register_duplicate_email_conflicts(client):
    payload = {"email": "dup@example.com", "password": "password123"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    assert client.post("/api/auth/register", json=payload).status_code == 409


def test_register_rejects_short_password(client):
    resp = client.post(
        "/api/auth/register", json={"email": "x@example.com", "password": "short"}
    )
    assert resp.status_code == 422  # Pydantic doğrulama hatası


def test_login_with_correct_credentials(client):
    client.post(
        "/api/auth/register", json={"email": "a@example.com", "password": "password123"}
    )
    resp = client.post(
        "/api/auth/token", data={"username": "a@example.com", "password": "password123"}
    )
    assert resp.status_code == 200
    assert resp.json()["token_type"] == "bearer"
    assert resp.json()["access_token"]


def test_login_with_wrong_password_fails(client):
    client.post(
        "/api/auth/register", json={"email": "b@example.com", "password": "password123"}
    )
    resp = client.post(
        "/api/auth/token", data={"username": "b@example.com", "password": "wrongpass"}
    )
    assert resp.status_code == 401


def test_me_requires_authentication(client):
    assert client.get("/api/auth/me").status_code == 401


def test_me_returns_current_user(auth_client):
    resp = auth_client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["email"] == "user@example.com"


def test_invalid_token_is_rejected(client):
    client.headers.update({"Authorization": "Bearer not-a-real-token"})
    assert client.get("/api/auth/me").status_code == 401
