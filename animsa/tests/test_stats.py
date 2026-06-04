"""İstatistik uç noktasının entegrasyon testleri."""

from __future__ import annotations


def test_stats_empty_account(auth_client):
    stats = auth_client.get("/api/stats").json()
    assert stats["deck_count"] == 0
    assert stats["card_count"] == 0
    assert stats["total_reviews"] == 0
    assert stats["accuracy"] == 0.0
    assert len(stats["reviews_last_7_days"]) == 7


def test_stats_counts_decks_and_cards(auth_client, deck_id):
    auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "1"})
    auth_client.post(f"/api/decks/{deck_id}/cards", json={"front": "b", "back": "2"})
    stats = auth_client.get("/api/stats").json()
    assert stats["deck_count"] == 1
    assert stats["card_count"] == 2
    assert stats["due_count"] == 2


def test_stats_accuracy_after_reviews(auth_client, deck_id):
    card = auth_client.post(
        f"/api/decks/{deck_id}/cards", json={"front": "a", "back": "1"}
    ).json()
    # Bir başarılı (5) ve bir başarısız (1) tekrar -> doğruluk 0.5
    auth_client.post(f"/api/review/{card['id']}", json={"quality": 5})
    auth_client.post(f"/api/review/{card['id']}", json={"quality": 1})
    stats = auth_client.get("/api/stats").json()
    assert stats["total_reviews"] == 2
    assert stats["accuracy"] == 0.5
    # Bugünün tekrar sayısı 2 olmalı.
    assert stats["reviews_last_7_days"][-1]["count"] == 2
