import os
from secrets import compare_digest
from typing import Annotated

import sentry_sdk
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import PlainTextResponse

if dsn := os.getenv("SENTRY_DSN"):
    sentry_sdk.init(dsn=dsn, data_collection={"stack_frame_variables": False})

app = FastAPI()


@app.get("/ping", response_class=PlainTextResponse)
def ping() -> str:
    return "pong"


@app.post("/sentry-debug", include_in_schema=False)
def sentry_debug(authorization: Annotated[str, Header()] = "") -> None:
    token = os.getenv("SENTRY_TEST_TOKEN")
    if not token or not compare_digest(
        authorization.encode(), f"Bearer {token}".encode()
    ):
        raise HTTPException(status_code=404)

    raise RuntimeError("Sentry deployment check")
