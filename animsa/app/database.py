"""Veri tabanı bağlantısı ve oturum (session) yönetimi."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings

# SQLite, varsayılan olarak bağlantıyı oluşturan iş parçacığına kilitler;
# FastAPI farklı iş parçacıkları kullanabildiği için bu kontrolü gevşetiyoruz.
_connect_args = (
    {"check_same_thread": False}
    if settings.database_url.startswith("sqlite")
    else {}
)

engine = create_engine(settings.database_url, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


class Base(DeclarativeBase):
    """Tüm ORM modellerinin türediği taban sınıf."""


def get_db() -> Generator[Session, None, None]:
    """İstek başına bir veri tabanı oturumu sağlayan FastAPI bağımlılığı."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
