"""Zaman yardımcıları.

Uygulama genelinde tek bir zaman kaynağı kullanmak, tutarlı karşılaştırmalar
yapmayı ve testlerde zamanı taklit etmeyi kolaylaştırır. Tüm zaman damgaları
"naive" (saat dilimi bilgisi olmayan) UTC olarak saklanır; bu sayede SQLite
gibi saat dilimi tutmayan veri tabanlarında karşılaştırma hataları yaşanmaz.
"""

from __future__ import annotations

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Saat dilimi bilgisi taşımayan (naive) güncel UTC zamanı döndürür."""
    return datetime.now(UTC).replace(tzinfo=None)
