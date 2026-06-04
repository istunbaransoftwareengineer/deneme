"""Uygulama yapılandırması.

Ayarlar ortam değişkenlerinden (``ANIMSA_`` ön ekiyle) veya bir ``.env``
dosyasından okunur. Üretimde en azından ``ANIMSA_SECRET_KEY`` değeri
mutlaka güçlü ve gizli bir değerle değiştirilmelidir.
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="ANIMSA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Anımsa"
    # Üretimde MUTLAKA override edin: `export ANIMSA_SECRET_KEY=...`
    secret_key: str = "dev-only-secret-change-me"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24  # 1 gün
    database_url: str = "sqlite:///./animsa.db"


@lru_cache
def get_settings() -> Settings:
    """Ayarları tekil (singleton) olarak döndürür."""
    return Settings()


settings = get_settings()
