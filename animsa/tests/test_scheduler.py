"""SM-2 zamanlama algoritmasının birim testleri.

Algoritma saf (pure) ve yan etkisiz olduğu için doğrudan, veri tabanı veya
HTTP katmanına gerek kalmadan test edilebilir.
"""

from __future__ import annotations

from datetime import datetime, timedelta

import pytest

from app.scheduler import (
    DEFAULT_EASE_FACTOR,
    MIN_EASE_FACTOR,
    CardState,
    review,
)

FIXED_NOW = datetime(2026, 1, 1, 12, 0, 0)


def test_first_successful_review_sets_interval_to_one_day():
    outcome = review(CardState(), quality=4, now=FIXED_NOW)
    assert outcome.repetitions == 1
    assert outcome.interval == 1
    assert outcome.due_at == FIXED_NOW + timedelta(days=1)


def test_second_successful_review_sets_interval_to_six_days():
    state = CardState(repetitions=1, interval=1, ease_factor=DEFAULT_EASE_FACTOR)
    outcome = review(state, quality=4, now=FIXED_NOW)
    assert outcome.repetitions == 2
    assert outcome.interval == 6


def test_third_review_multiplies_interval_by_ease_factor():
    state = CardState(repetitions=2, interval=6, ease_factor=2.5)
    outcome = review(state, quality=4, now=FIXED_NOW)
    # 6 * 2.5 = 15
    assert outcome.repetitions == 3
    assert outcome.interval == 15


def test_failed_review_resets_progress():
    state = CardState(repetitions=5, interval=40, ease_factor=2.6)
    outcome = review(state, quality=1, now=FIXED_NOW)
    assert outcome.repetitions == 0
    assert outcome.interval == 1
    assert outcome.due_at == FIXED_NOW + timedelta(days=1)


def test_perfect_recall_increases_ease_factor():
    outcome = review(CardState(), quality=5, now=FIXED_NOW)
    assert outcome.ease_factor > DEFAULT_EASE_FACTOR


def test_hard_recall_decreases_ease_factor():
    # quality=3 başarılıdır ama kolaylık katsayısını düşürür.
    outcome = review(CardState(), quality=3, now=FIXED_NOW)
    assert outcome.ease_factor < DEFAULT_EASE_FACTOR


def test_ease_factor_never_drops_below_minimum():
    state = CardState(repetitions=0, interval=0, ease_factor=MIN_EASE_FACTOR)
    # Tekrar tekrar düşük kalite verince katsayı alt sınırda kalmalı.
    for _ in range(10):
        outcome = review(state, quality=0, now=FIXED_NOW)
        state = CardState(outcome.repetitions, outcome.interval, outcome.ease_factor)
    assert state.ease_factor == MIN_EASE_FACTOR


@pytest.mark.parametrize("quality", [-1, 6, 10, -5])
def test_invalid_quality_raises(quality):
    with pytest.raises(ValueError):
        review(CardState(), quality=quality, now=FIXED_NOW)


@pytest.mark.parametrize("quality", [0, 1, 2, 3, 4, 5])
def test_valid_quality_accepted(quality):
    # Hata fırlatmamalı.
    review(CardState(), quality=quality, now=FIXED_NOW)


def test_ease_factor_formula_known_value():
    # quality=4 için: EF + (0.1 - 1*(0.08 + 1*0.02)) = 2.5 + 0.0 = 2.5
    outcome = review(CardState(ease_factor=2.5), quality=4, now=FIXED_NOW)
    assert outcome.ease_factor == 2.5
