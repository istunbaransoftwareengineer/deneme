"""SM-2 aralıklı tekrar zamanlama algoritması.

SuperMemo-2 (Wozniak, 1990) algoritmasının saf (pure), bağımlılıksız bir
uygulaması. Bir kartın tekrar kalitesine göre; bir sonraki tekrar aralığını,
güncellenmiş kolaylık katsayısını (ease factor) ve tekrar sayısını hesaplar.

Bu mantığı web ve veri tabanı katmanlarından bağımsız, yan etkisiz bir modülde
tutmak; birim testlerini kolaylaştırır ve algoritmayı tek başına anlaşılır kılar.

Kalite (quality) ölçeği 0-5 arasındadır:
    0-2 -> hatırlanamadı (tekrar baştan başlar)
    3-5 -> hatırlandı (3: zorlanarak ... 5: çok kolay)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

#: Kolaylık katsayısı bu değerin altına düşemez (SM-2 kuralı).
MIN_EASE_FACTOR = 1.3
#: Yeni kartların başlangıç kolaylık katsayısı.
DEFAULT_EASE_FACTOR = 2.5
#: Bu eşik ve üzeri kalite "başarılı hatırlama" sayılır.
PASS_THRESHOLD = 3


@dataclass(frozen=True)
class CardState:
    """Bir kartın değişmez (immutable) zamanlama durumu."""

    repetitions: int = 0
    interval: int = 0  # bir sonraki tekrara kalan gün sayısı
    ease_factor: float = DEFAULT_EASE_FACTOR


@dataclass(frozen=True)
class ReviewOutcome:
    """Bir tekrarın uygulanması sonucunda oluşan yeni durum."""

    repetitions: int
    interval: int
    ease_factor: float
    due_at: datetime


def _utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def review(state: CardState, quality: int, *, now: datetime | None = None) -> ReviewOutcome:
    """Tek bir tekrarı uygular ve güncellenmiş zamanlama durumunu döndürür.

    Args:
        state: Kartın mevcut zamanlama durumu.
        quality: 0-5 aralığında hatırlama kalitesi (>=3 başarılı sayılır).
        now: Referans zaman (varsayılan: güncel UTC). Testlerde enjekte edilebilir.

    Returns:
        Yeni aralık, kolaylık katsayısı, tekrar sayısı ve mutlak son tarih (due_at).

    Raises:
        ValueError: ``quality`` 0-5 aralığı dışındaysa.
    """
    if not 0 <= quality <= 5:
        raise ValueError("quality 0 ile 5 arasında olmalıdır")

    now = now or _utcnow()

    if quality < PASS_THRESHOLD:
        # Hatırlanamadı: öğrenme ilerlemesi sıfırlanır, kart yarın tekrar görünür.
        repetitions = 0
        interval = 1
    else:
        repetitions = state.repetitions + 1
        if repetitions == 1:
            interval = 1
        elif repetitions == 2:
            interval = 6
        else:
            interval = round(state.interval * state.ease_factor)

    # Kolaylık katsayısını SM-2 formülüyle güncelle ve alt sınıra kıstır.
    ease_factor = state.ease_factor + (
        0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02)
    )
    ease_factor = max(MIN_EASE_FACTOR, ease_factor)

    return ReviewOutcome(
        repetitions=repetitions,
        interval=interval,
        ease_factor=round(ease_factor, 4),
        due_at=now + timedelta(days=interval),
    )
