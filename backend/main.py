"""FastAPI entrypoint serving /api/* routes and the 9-page static frontend."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIR
from backend.data.loader import get_dataset
from backend.ml.predictor import ensure_trained
from backend.routers import analytics, health, live, model, predict


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_dataset()
    ensure_trained()
    yield


app = FastAPI(
    title="Global Rocket Launch Analytics & Success Prediction",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def _no_stale_static_cache(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".html", ".js", ".css")):
        response.headers["Cache-Control"] = "no-store, max-age=0"
    return response

app.include_router(health.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")
app.include_router(predict.router, prefix="/api")
app.include_router(live.router, prefix="/api")
app.include_router(model.router, prefix="/api")

if FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
