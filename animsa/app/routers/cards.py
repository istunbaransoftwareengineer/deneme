"""Kart (card) CRUD uç noktaları.

Oluşturma ve listeleme deste altında yuvalanmıştır
(``/api/decks/{deck_id}/cards``); tekil kart işlemleri ise düz yoldadır
(``/api/cards/{card_id}``).
"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app import models, schemas
from app.deps import CurrentUser, DbSession
from app.routers.decks import get_owned_deck

router = APIRouter(tags=["cards"])


def get_owned_card(card_id: int, db: DbSession, user: models.User) -> models.Card:
    """Kartı getirir; yoksa veya kullanıcıya ait değilse 404 verir."""
    card = db.get(models.Card, card_id)
    if card is None or card.deck.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Kart bulunamadı")
    return card


@router.post(
    "/api/decks/{deck_id}/cards",
    response_model=schemas.CardOut,
    status_code=status.HTTP_201_CREATED,
)
def create_card(
    deck_id: int, payload: schemas.CardCreate, db: DbSession, user: CurrentUser
) -> models.Card:
    deck = get_owned_deck(deck_id, db, user)
    card = models.Card(deck_id=deck.id, front=payload.front, back=payload.back)
    db.add(card)
    db.commit()
    db.refresh(card)
    return card


@router.get("/api/decks/{deck_id}/cards", response_model=list[schemas.CardOut])
def list_cards(deck_id: int, db: DbSession, user: CurrentUser) -> list[models.Card]:
    deck = get_owned_deck(deck_id, db, user)
    return list(
        db.scalars(
            select(models.Card)
            .where(models.Card.deck_id == deck.id)
            .order_by(models.Card.created_at.asc())
        )
    )


@router.get("/api/cards/{card_id}", response_model=schemas.CardOut)
def get_card(card_id: int, db: DbSession, user: CurrentUser) -> models.Card:
    return get_owned_card(card_id, db, user)


@router.patch("/api/cards/{card_id}", response_model=schemas.CardOut)
def update_card(
    card_id: int, payload: schemas.CardUpdate, db: DbSession, user: CurrentUser
) -> models.Card:
    card = get_owned_card(card_id, db, user)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(card, field, value)
    db.commit()
    db.refresh(card)
    return card


@router.delete("/api/cards/{card_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_card(card_id: int, db: DbSession, user: CurrentUser) -> None:
    card = get_owned_card(card_id, db, user)
    db.delete(card)
    db.commit()
