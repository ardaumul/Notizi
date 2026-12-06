"""Notİzi – uygulama giriş noktası.

Çalıştırma:  uvicorn app.main:app --reload
Arayüz:      http://127.0.0.1:8000
API belgesi: http://127.0.0.1:8000/docs   (FastAPI otomatik üretir; sunumda API'yi göstermek için)
"""
from __future__ import annotations

import logging

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .config import ROOT_DIR

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="Notİzi API", version="0.3.0",
              description="Kaynağını gösteren LLM tabanlı ders çalışma asistanı (BM 445)")
app.include_router(router)


@app.middleware("http")
async def no_stale_frontend(request, call_next):
    """Arayüz dosyaları her açılışta yeniden doğrulansın: kod güncellenince
    tarayıcı eski app.js/style.css'i önbellekten göstermesin."""
    resp = await call_next(request)
    if not request.url.path.startswith("/api"):
        resp.headers["Cache-Control"] = "no-cache"
    return resp

# Arayüz ayrı bir istemcidir: yalnızca /api uç noktalarıyla konuşur, API anahtarını hiç görmez.
app.mount("/", StaticFiles(directory=ROOT_DIR / "frontend", html=True), name="frontend")
