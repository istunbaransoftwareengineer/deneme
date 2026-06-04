"""Kimlik doğrulama uç noktaları: kayıt, giriş ve profil."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app import models, schemas, security
from app.deps import CurrentUser, DbSession

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.UserCreate, db: DbSession) -> models.User:
    """Yeni bir kullanıcı hesabı oluşturur."""
    exists = db.scalar(select(models.User).where(models.User.email == payload.email))
    if exists is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Bu e-posta adresi zaten kayıtlı",
        )
    user = models.User(
        email=payload.email,
        hashed_password=security.hash_password(payload.password),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/token", response_model=schemas.Token)
def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    db: DbSession,
) -> schemas.Token:
    """OAuth2 parola akışıyla giriş yapar ve bir erişim belirteci döndürür.

    ``username`` alanına e-posta, ``password`` alanına parola girilir.
    """
    user = db.scalar(select(models.User).where(models.User.email == form.username))
    if user is None or not security.verify_password(form.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-posta veya parola hatalı",
            headers={"WWW-Authenticate": "Bearer"},
        )
    token = security.create_access_token(subject=str(user.id))
    return schemas.Token(access_token=token)


@router.get("/me", response_model=schemas.UserOut)
def me(current_user: CurrentUser) -> models.User:
    """Oturum açmış kullanıcının profilini döndürür."""
    return current_user
