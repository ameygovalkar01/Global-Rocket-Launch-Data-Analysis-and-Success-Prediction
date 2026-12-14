"""FastAPI entrypoint serving /api/* routes and the 9-page static frontend."""
from __future__ import annotations

import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException as StarletteHTTPException

from backend.config import FRONTEND_DIR
from backend.data.loader import get_dataset
from backend.errors import APIError, REQUEST_ID, error_envelope
from backend.ml.predictor import ensure_trained
from backend.routers import analytics, health, live, model, predict
from backend.services.api_client import utc_iso

logger = logging.getLogger("launch_analytics")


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
async def _request_id_middleware(request: Request, call_next):
    rid = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    request.state.request_id = rid
    REQUEST_ID.set(rid)
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


def _rid(request: Request) -> str:
    return getattr(request.state, "request_id", "")


@app.exception_handler(APIError)
async def _api_error_handler(request: Request, exc: APIError) -> JSONResponse:
    rid = _rid(request)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(exc.message, source=exc.source, note=exc.note or exc.message, request_id=rid, fetched_at=utc_iso()),
        headers={"X-Request-ID": rid},
    )


@app.exception_handler(RequestValidationError)
async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    rid = _rid(request)
    msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()[:3])
    return JSONResponse(
        status_code=422,
        content=error_envelope(msg, source="error", note=f"Validation failed: {msg}", request_id=rid, fetched_at=utc_iso()),
        headers={"X-Request-ID": rid},
    )


@app.exception_handler(StarletteHTTPException)  # covers fastapi.HTTPException incl. 404
async def _http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    rid = _rid(request)
    return JSONResponse(
        status_code=exc.status_code,
        content=error_envelope(str(exc.detail), source="error", note=str(exc.detail), request_id=rid, fetched_at=utc_iso()),
        headers={"X-Request-ID": rid},
    )


@app.exception_handler(Exception)
async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
    rid = _rid(request)
    logger.exception("Unhandled error request_id=%s path=%s", rid, request.url.path)  # real error + request id in logs
    return JSONResponse(
        status_code=500,
        content=error_envelope("Internal error", source="error", note="Internal error", request_id=rid, fetched_at=utc_iso()),
        headers={"X-Request-ID": rid},
    )  # never str(exc) — no stack trace in the body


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
