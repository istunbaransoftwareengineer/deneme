"""Deste uç noktalarının entegrasyon testleri (yetki izolasyonu dahil)."""

from __future__ import annotations


def _auth_headers(client, email):
    client.post("/api/auth/register", json={"email": email, "password": "password123"})
    token = client.post(
        "/api/auth/token", data={"username": email, "password": "password123"}
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_create_and_get_deck(auth_client):
    resp = auth_client.post("/api/decks", json={"name": "Tarih", "description": "Osmanlı"})
    assert resp.status_code == 201
    deck = resp.json()
    assert deck["name"] == "Tarih"
    assert deck["card_count"] == 0
    assert deck["due_count"] == 0

    got = auth_client.get(f"/api/decks/{deck['id']}")
    assert got.status_code == 200
    assert got.json()["id"] == deck["id"]


def test_list_decks_only_returns_own(auth_client, client):
    auth_client.post("/api/decks", json={"name": "Benim Destem"})
    # Başka bir kullanıcının destesi listelenmemeli.
    other = _auth_headers(client, "other@example.com")
    client.post("/api/decks", json={"name": "Başkasının Destesi"}, headers=other)

    decks = auth_client.get("/api/decks").json()
    names = [d["name"] for d in decks]
    assert "Benim Destem" in names
    assert "Başkasının Destesi" not in names


def test_update_deck(auth_client):
    deck_id = auth_client.post("/api/decks", json={"name": "Eski"}).json()["id"]
    resp = auth_client.patch(f"/api/decks/{deck_id}", json={"name": "Yeni"})
    assert resp.status_code == 200
    assert resp.json()["name"] == "Yeni"


def test_delete_deck(auth_client):
    deck_id = auth_client.post("/api/decks", json={"name": "Silinecek"}).json()["id"]
    assert auth_client.delete(f"/api/decks/{deck_id}").status_code == 204
    assert auth_client.get(f"/api/decks/{deck_id}").status_code == 404


def test_cannot_access_others_deck(auth_client, client):
    other = _auth_headers(client, "intruder@example.com")
    deck_id = client.post(
        "/api/decks", json={"name": "Gizli"}, headers=other
    ).json()["id"]
    # auth_client başka kullanıcıya ait desteye erişememeli.
    assert auth_client.get(f"/api/decks/{deck_id}").status_code == 404
    assert auth_client.delete(f"/api/decks/{deck_id}").status_code == 404
