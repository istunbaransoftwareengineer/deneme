"""Kart uç noktalarının entegrasyon testleri."""

from __future__ import annotations


def test_create_card_in_deck(auth_client, deck_id):
    resp = auth_client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "apple", "back": "elma"}
    )
    assert resp.status_code == 201
    card = resp.json()
    assert card["front"] == "apple"
    assert card["back"] == "elma"
    # Yeni kart hemen çalışmaya hazır olmalı (ease_factor = 2.5).
    assert card["ease_factor"] == 2.5
    assert card["repetitions"] == 0


def test_list_cards(auth_client, deck_id):
    auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "1"})
    auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "b", "back": "2"})
    cards = auth_client.get(f"/api/decks/{deck_id}/cards").json()
    assert len(cards) == 2


def test_deck_card_count_reflects_cards(auth_client, deck_id):
    auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "1"})
    deck = auth_client.get(f"/api/decks/{deck_id}").json()
    assert deck["card_count"] == 1
    assert deck["due_count"] == 1  # yeni kart hemen tekrara hazır


def test_update_card(auth_client, deck_id):
    card_id = auth_client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "old", "back": "x"}
    ).json()["id"]
    resp = auth_client.patch(f"/api/cards/{card_id}", json={"front": "new"})
    assert resp.status_code == 200
    assert resp.json()["front"] == "new"
    assert resp.json()["back"] == "x"  # değişmeyen alan korunmalı


def test_delete_card(auth_client, deck_id):
    card_id = auth_client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "1"}
    ).json()["id"]
    assert auth_client.delete(f"/api/cards/{card_id}").status_code == 204
    assert auth_client.get(f"/api/cards/{card_id}").status_code == 404


def test_cannot_add_card_to_missing_deck(auth_client):
    resp = auth_client.post("/api/decks/9999/cards", json={"front": "a", "back": "1"})
    assert resp.status_code == 404


def test_card_validation_rejects_empty_front(auth_client, deck_id):
    resp = auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "", "back": "x"})
    assert resp.status_code == 422
