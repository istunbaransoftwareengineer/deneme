"""Tekrar (review) uç noktaları — SM-2 algoritmasının uygulandığı yer."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Query
from sqlalchemy import select

from app import models, schemas
from app.clock import utcnow
from app.deps import CurrentUser, DbSession
from app.routers.cards import get_owned_card
from app.scheduler import CardState
from app.scheduler import review as sm2_review

router = APIRouter(prefix="/api/review", tags=["review"])


@router.get("/queue", response_model=list[schemas.CardOut])
def review_queue(
    db: DbSession,
    user: CurrentUser,
    deck_id: Annotated[int | None, Query(description="Yalnızca bu desteyle sınırla")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[models.Card]:
    """Tekrar zamanı gelmiş (due_at <= şimdi) kartları, en eskiden başlayarak döndürür."""
    now = utcnow()
    stmt = (
        select(models.Card)
        .join(models.Deck, models.Card.deck_id == models.Deck.id)
        .where(models.Deck.owner_id == user.id, models.Card.due_at <= now)
    )
    if deck_id is not None:
        stmt = stmt.where(models.Card.deck_id == deck_id)
    stmt = stmt.order_by(models.Card.due_at.asc()).limit(limit)
    return list(db.scalars(stmt))


@router.post("/{card_id}", response_model=schemas.ReviewResult)
def submit_review(
    card_id: int, payload: schemas.ReviewIn, db: DbSession, user: CurrentUser
) -> schemas.ReviewResult:
    """Bir kartın tekrar sonucunu kaydeder ve SM-2 ile yeniden zamanlar."""
    card = get_owned_card(card_id, db, user)
    previous_interval = card.interval

    outcome = sm2_review(
        CardState(
            repetitions=card.repetitions,
            interval=card.interval,
            ease_factor=card.ease_factor,
        ),
        payload.quality,
    )

    card.repetitions = outcome.repetitions
    card.interval = outcome.interval
    card.ease_factor = outcome.ease_factor
    card.due_at = outcome.due_at
    card.last_reviewed_at = utcnow()

    db.add(
        models.ReviewLog(
            card_id=card.id,
            quality=payload.quality,
            interval_after=outcome.interval,
            ease_after=outcome.ease_factor,
        )
    )
    db.commit()
    db.refresh(card)

    return schemas.ReviewResult(
        card=schemas.CardOut.model_validate(card),
        previous_interval=previous_interval,
        next_interval=outcome.interval,
        due_at=outcome.due_at,
    )
