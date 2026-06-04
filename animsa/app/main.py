"""Anımsa FastAPI uygulamasının giriş noktası."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.config import settings
from app.database import Base, engine
from app.routers import auth, cards, decks, review, stats

DESCRIPTION = """
**Anımsa**, aralıklı tekrar (spaced repetition) yöntemiyle kalıcı öğrenmeyi
hedefleyen bir kart çalışma platformudur. Tekrar zamanlaması, kanıta dayalı
**SM-2** algoritmasıyla her kart için ayrı ayrı optimize edilir.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Uygulama açılışında tabloları oluştur (yoksa).
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description=DESCRIPTION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=False,
)

app.include_router(auth.router)
app.include_router(decks.router)
app.include_router(cards.router)
app.include_router(review.router)
app.include_router(stats.router)


@app.get("/api/health", tags=["meta"])
def health() -> dict:
    """Basit sağlık kontrolü uç noktası."""
    return {"status": "ok", "app": settings.app_name, "version": "1.0.0"}


# ── Statik arayüz (Single Page App) ───────────────────────────────────────
_WEB_DIR = Path(__file__).resolve().parent.parent / "web"
if _WEB_DIR.exists():
    app.mount("/app", StaticFiles(directory=str(_WEB_DIR), html=True), name="web")

    @app.get("/", include_in_schema=False)
    def root() -> RedirectResponse:
        return RedirectResponse(url="/app/")
