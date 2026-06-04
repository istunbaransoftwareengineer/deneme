"""Güvenlik yardımcıları: parola özetleme ve JWT.

Bilinçli bir tasarım kararı olarak yalnızca Python standart kütüphanesi
kullanılır (üçüncü parti kripto bağımlılığı yoktur):

* Parolalar **PBKDF2-HMAC-SHA256** ile, kullanıcıya özel rastgele tuz (salt)
  ve OWASP'ın önerdiği yüksek iterasyon sayısıyla özetlenir.
* Oturum belirteçleri (token) **HS256** imzalı **JWT** olarak üretilir.

Bu yaklaşım her ortamda hatasız çalışır ve şifrelemenin nasıl işlediğini
şeffaf biçimde gösterir.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time

from app.config import settings

# ──────────────────────────────────────────────────────────────────────────
# Parola özetleme (PBKDF2-HMAC-SHA256)
# ──────────────────────────────────────────────────────────────────────────
_PBKDF2_ITERATIONS = 240_000
_PBKDF2_ALGORITHM = "pbkdf2_sha256"


def hash_password(password: str) -> str:
    """Parolayı tuzlayarak özetler ve ``algo$iter$salt$hash`` formatında döndürür."""
    salt = os.urandom(16)
    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _PBKDF2_ITERATIONS)
    salt_b64 = base64.b64encode(salt).decode("ascii")
    hash_b64 = base64.b64encode(derived).decode("ascii")
    return f"{_PBKDF2_ALGORITHM}${_PBKDF2_ITERATIONS}${salt_b64}${hash_b64}"


def verify_password(password: str, stored: str) -> bool:
    """Düz metin parolayı, saklanan özet ile zaman-sabiti karşılaştırmayla doğrular."""
    try:
        algorithm, iterations_s, salt_b64, hash_b64 = stored.split("$")
        if algorithm != _PBKDF2_ALGORITHM:
            return False
        iterations = int(iterations_s)
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
    except (ValueError, TypeError):
        return False

    derived = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(derived, expected)


# ──────────────────────────────────────────────────────────────────────────
# JWT (HS256) — standart kütüphaneyle
# ──────────────────────────────────────────────────────────────────────────
class InvalidToken(Exception):
    """Geçersiz, bozuk veya süresi dolmuş belirteç (token)."""


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode(segment + padding)


def _sign(signing_input: bytes) -> bytes:
    return hmac.new(settings.secret_key.encode("utf-8"), signing_input, hashlib.sha256).digest()


def create_access_token(subject: str, *, expires_minutes: int | None = None) -> str:
    """Verilen özne (genellikle kullanıcı kimliği) için imzalı bir JWT üretir."""
    if expires_minutes is None:
        expires_minutes = settings.access_token_expire_minutes
    issued_at = int(time.time())
    payload = {"sub": subject, "iat": issued_at, "exp": issued_at + expires_minutes * 60}

    header = {"alg": settings.algorithm, "typ": "JWT"}
    segments = [
        _b64url_encode(json.dumps(header, separators=(",", ":")).encode("utf-8")),
        _b64url_encode(json.dumps(payload, separators=(",", ":")).encode("utf-8")),
    ]
    signing_input = ".".join(segments).encode("ascii")
    segments.append(_b64url_encode(_sign(signing_input)))
    return ".".join(segments)


def decode_access_token(token: str) -> dict:
    """JWT'yi doğrular ve gövdesini (payload) döndürür; aksi halde hata fırlatır."""
    try:
        header_b64, payload_b64, signature_b64 = token.split(".")
    except ValueError as exc:
        raise InvalidToken("belirteç biçimi hatalı") from exc

    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected = _sign(signing_input)
    try:
        provided = _b64url_decode(signature_b64)
    except (ValueError, TypeError) as exc:
        raise InvalidToken("imza çözülemedi") from exc

    if not hmac.compare_digest(expected, provided):
        raise InvalidToken("imza doğrulanamadı")

    payload = json.loads(_b64url_decode(payload_b64))
    if "exp" in payload and time.time() > payload["exp"]:
        raise InvalidToken("belirtecin süresi dolmuş")
    return payload
