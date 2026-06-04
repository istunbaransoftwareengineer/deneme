"""Pydantic v2 şemaları (istek/yanıt veri sözleşmeleri)."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


# ── Kullanıcı & Kimlik Doğrulama ────────────────────────────────────────
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ── Desteler ────────────────────────────────────────────────────────────
class DeckCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = Field(default="", max_length=500)


class DeckUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class DeckOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    created_at: datetime
    card_count: int = 0
    due_count: int = 0


# ── Kartlar ───────────────────────────────────────────────────────────────
class CardCreate(BaseModel):
    front: str = Field(min_length=1, max_length=2000)
    back: str = Field(min_length=1, max_length=2000)


class CardUpdate(BaseModel):
    front: str | None = Field(default=None, min_length=1, max_length=2000)
    back: str | None = Field(default=None, min_length=1, max_length=2000)


class CardOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    deck_id: int
    front: str
    back: str
    repetitions: int
    interval: int
    ease_factor: float
    due_at: datetime
    last_reviewed_at: datetime | None
    created_at: datetime


# ── Tekrar (Review) ────────────────────────────────────────────────────────
class ReviewIn(BaseModel):
    quality: int = Field(ge=0, le=5, description="0-5 hatırlama kalitesi (>=3 başarılı)")


class ReviewResult(BaseModel):
    card: CardOut
    previous_interval: int
    next_interval: int
    due_at: datetime


# ── İstatistikler ───────────────────────────────────────────────────────────
class DailyCount(BaseModel):
    date: str
    count: int


class StatsOut(BaseModel):
    deck_count: int
    card_count: int
    due_count: int
    total_reviews: int
    accuracy: float = Field(description="Başarılı tekrar oranı (0-1)")
    reviews_last_7_days: list[DailyCount]
