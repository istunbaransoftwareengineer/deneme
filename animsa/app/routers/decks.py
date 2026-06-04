"""Deste (deck) CRUD uç noktaları."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app import models, schemas
from app.clock import utcnow
from app.deps import CurrentUser, DbSession

router = APIRouter(prefix="/api/decks", tags=["decks"])


def get_owned_deck(deck_id: int, db: DbSession, user: models.User) -> models.Deck:
    """Desteyi getirir; mevcut değilse veya kullanıcıya ait değilse 404 verir."""
    deck = db.get(models.Deck, deck_id)
    if deck is None or deck.owner_id != user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deste bulunamadı")
    return deck


def _attach_counts(decks: list[models.Deck], db: DbSession) -> list[schemas.DeckOut]:
    """Destelere kart sayısı ve "vakti gelmiş" kart sayısını verimli biçimde ekler.

    N+1 sorgu sorununu önlemek için sayımlar tek seferde, gruplanmış olarak alınır.
    """
    if not decks:
        return []
    deck_ids = [d.id for d in decks]
    now = utcnow()

    total_rows = db.execute(
        select(models.Card.deck_id, func.count(models.Card.id))
        .where(models.Card.deck_id.in_(deck_ids))
        .group_by(models.Card.deck_id)
    ).all()
    due_rows = db.execute(
        select(models.Card.deck_id, func.count(models.Card.id))
        .where(models.Card.deck_id.in_(deck_ids), models.Card.due_at <= now)
        .group_by(models.Card.deck_id)
    ).all()
    total_by_deck = dict(total_rows)
    due_by_deck = dict(due_rows)

    result = []
    for deck in decks:
        out = schemas.DeckOut.model_validate(deck)
        out.card_count = total_by_deck.get(deck.id, 0)
        out.due_count = due_by_deck.get(deck.id, 0)
        result.append(out)
    return result


@router.post("", response_model=schemas.DeckOut, status_code=status.HTTP_201_CREATED)
def create_deck(payload: schemas.DeckCreate, db: DbSession, user: CurrentUser) -> schemas.DeckOut:
    deck = models.Deck(owner_id=user.id, name=payload.name, description=payload.description)
    db.add(deck)
    db.commit()
    db.refresh(deck)
    return schemas.DeckOut.model_validate(deck)


@router.get("", response_model=list[schemas.DeckOut])
def list_decks(db: DbSession, user: CurrentUser) -> list[schemas.DeckOut]:
    decks = list(
        db.scalars(
            select(models.Deck)
            .where(models.Deck.owner_id == user.id)
            .order_by(models.Deck.created_at.desc())
        )
    )
    return _attach_counts(decks, db)


@router.get("/{deck_id}", response_model=schemas.DeckOut)
def get_deck(deck_id: int, db: DbSession, user: CurrentUser) -> schemas.DeckOut:
    deck = get_owned_deck(deck_id, db, user)
    return _attach_counts([deck], db)[0]


@router.patch("/{deck_id}", response_model=schemas.DeckOut)
def update_deck(
    deck_id: int, payload: schemas.DeckUpdate, db: DbSession, user: CurrentUser
) -> schemas.DeckOut:
    deck = get_owned_deck(deck_id, db, user)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(deck, field, value)
    db.commit()
    db.refresh(deck)
    return _attach_counts([deck], db)[0]


@router.delete("/{deck_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_deck(deck_id: int, db: DbSession, user: CurrentUser) -> None:
    deck = get_owned_deck(deck_id, db, user)
    db.delete(deck)
    db.commit()
