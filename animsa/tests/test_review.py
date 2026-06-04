"""Tekrar akışının entegrasyon testleri (SM-2 uçtan uca)."""

from __future__ import annotations


def _add_card(client, deck_id, front="apple", back="elma"):
    return client.post(
        f"/api/decks/{deck_id}/cards", json={"front": front, "back": back}
    ).json()


def test_new_card_appears_in_queue(auth_client, deck_id):
    _add_card(auth_client, deck_id)
    queue = auth_client.get("/api/review/queue").json()
    assert len(queue) == 1


def test_successful_review_schedules_card_forward(auth_client, deck_id):
    card = _add_card(auth_client, deck_id)
    resp = auth_client.post(f"/api/review/{card['id']}", json={"quality": 4})
    assert resp.status_code == 200
    result = resp.json()
    assert result["previous_interval"] == 0
    assert result["next_interval"] == 1
    assert result["card"]["repetitions"] == 1

    # Artık yarına ertelendiği için kuyrukta görünmemeli.
    assert auth_client.get("/api/review/queue").json() == []


def test_failed_review_keeps_card_due_soon(auth_client, deck_id):
    card = _add_card(auth_client, deck_id)
    # Önce ilerlet, sonra başarısız ol.
    auth_client.post(f"/api/review/{card['id']}", json={"quality": 5})
    resp = auth_client.post(f"/api/review/{card['id']}", json={"quality": 1})
    assert resp.json()["card"]["repetitions"] == 0  # ilerleme sıfırlandı


def test_review_invalid_quality_rejected(auth_client, deck_id):
    card = _add_card(auth_client, deck_id)
    assert auth_client.post(f"/api/review/{card['id']}", json={"quality": 9}).status_code == 422


def test_review_requires_authentication(auth_client, deck_id):
    card = _add_card(auth_client, deck_id)
    # Authorization başlığını kaldırınca tekrar gönderilememeli.
    del auth_client.headers["Authorization"]
    assert auth_client.post(f"/api/review/{card['id']}", json={"quality": 4}).status_code == 401


def test_queue_can_filter_by_deck(auth_client, deck_id):
    other_deck = auth_client.post("/api/decks", json={"name": "Diğer"}).json()["id"]
    _add_card(auth_client, deck_id)
    _add_card(auth_client, other_deck)
    filtered = auth_client.get(f"/api/review/queue?deck_id={deck_id}").json()
    assert len(filtered) == 1
    assert filtered[0]["deck_id"] == deck_id
