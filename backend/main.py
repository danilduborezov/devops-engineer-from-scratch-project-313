"""Configure the FastAPI application and its operational endpoints."""

import os
from pathlib import Path
from secrets import compare_digest
from typing import Annotated

import sentry_sdk
from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse

from .database import lifespan
from .links import router

load_dotenv()

if dsn := os.getenv("SENTRY_DSN"):
    sentry_sdk.init(dsn=dsn, data_collection={"stack_frame_variables": False})

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
    expose_headers=["Content-Range"],
)
app.include_router(router)


@app.get("/ping", response_class=PlainTextResponse)
def ping() -> str:
    """Return the plain-text response used by the Render health check."""
    return "pong"


@app.post("/sentry-debug", include_in_schema=False)
def sentry_debug(authorization: Annotated[str, Header()] = "") -> None:
    """Raise a test exception to verify error reporting from the deployed app.

    Args:
        authorization: Authorization header containing the bearer token configured
            in SENTRY_TEST_TOKEN.

    Raises:
        HTTPException: The test route is disabled or the token is invalid (404).
        RuntimeError: The deliberate exception sent to the configured monitor.
    """
    token = os.getenv("SENTRY_TEST_TOKEN")
    if not token or not compare_digest(
        authorization.encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(status_code=404)

    raise RuntimeError("Sentry deployment check")


public_dir = Path(__file__).resolve().parents[1] / "public"
if public_dir.is_dir():
    app.frontend("/", directory=public_dir, fallback=None)
