"""İstatistik uç noktası — kullanıcının öğrenme ilerlemesinin özeti."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter
from sqlalchemy import func, select

from app import models, schemas
from app.clock import utcnow
from app.deps import CurrentUser, DbSession

router = APIRouter(prefix="/api/stats", tags=["stats"])


def _user_cards_subquery(user_id: int):
    """Kullanıcıya ait kartların kimliklerini veren alt sorgu."""
    return (
        select(models.Card.id)
        .join(models.Deck, models.Card.deck_id == models.Deck.id)
        .where(models.Deck.owner_id == user_id)
        .scalar_subquery()
    )


@router.get("", response_model=schemas.StatsOut)
def get_stats(db: DbSession, user: CurrentUser) -> schemas.StatsOut:
    now = utcnow()
    card_ids = _user_cards_subquery(user.id)

    deck_count = db.scalar(
        select(func.count(models.Deck.id)).where(models.Deck.owner_id == user.id)
    )
    card_count = db.scalar(
        select(func.count(models.Card.id)).where(models.Card.id.in_(card_ids))
    )
    due_count = db.scalar(
        select(func.count(models.Card.id)).where(
            models.Card.id.in_(card_ids), models.Card.due_at <= now
        )
    )
    total_reviews = db.scalar(
        select(func.count(models.ReviewLog.id)).where(models.ReviewLog.card_id.in_(card_ids))
    )
    passed_reviews = db.scalar(
        select(func.count(models.ReviewLog.id)).where(
            models.ReviewLog.card_id.in_(card_ids), models.ReviewLog.quality >= 3
        )
    )
    accuracy = round(passed_reviews / total_reviews, 4) if total_reviews else 0.0

    # Son 7 günün (bugün dahil) günlük tekrar sayıları.
    window_start = now - timedelta(days=6)
    rows = db.execute(
        select(func.date(models.ReviewLog.reviewed_at), func.count(models.ReviewLog.id))
        .where(
            models.ReviewLog.card_id.in_(card_ids),
            models.ReviewLog.reviewed_at >= window_start,
        )
        .group_by(func.date(models.ReviewLog.reviewed_at))
    ).all()
    counts_by_date = {str(date): count for date, count in rows}

    last_7_days = [
        schemas.DailyCount(
            date=(now.date() - timedelta(days=offset)).isoformat(),
            count=counts_by_date.get((now.date() - timedelta(days=offset)).isoformat(), 0),
        )
        for offset in range(6, -1, -1)
    ]

    return schemas.StatsOut(
        deck_count=deck_count or 0,
        card_count=card_count or 0,
        due_count=due_count or 0,
        total_reviews=total_reviews or 0,
        accuracy=accuracy,
        reviews_last_7_days=last_7_days,
    )
