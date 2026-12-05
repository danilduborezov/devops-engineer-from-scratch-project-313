"""Validate link queries, build responses, and translate write conflicts."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Annotated

from fastapi import HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from psycopg.errors import UniqueViolation
from pydantic import AfterValidator, Field, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from .models import SHORT_NAME_CONSTRAINT, Link, LinkResponse


def link_response(link: Link, request: Request) -> LinkResponse:
    """Build the public representation and resolve its absolute short URL.

    Args:
        link: Stored link with a database-assigned ID.
        request: Incoming request used as the fallback URL base.

    Returns:
        A link response using BASE_URL or the incoming request URL base.
    """
    if base_url := os.getenv("BASE_URL"):
        path = request.app.url_path_for("redirect_link", short_name=link.short_name)
        short_url = f"{base_url.rstrip('/')}{path}"
    else:
        short_url = str(request.url_for("redirect_link", short_name=link.short_name))
    return LinkResponse(
        id=link.id,
        original_url=link.original_url,
        short_name=link.short_name,
        short_url=short_url,
    )


@contextmanager
def link_transaction(session: Session) -> Iterator[None]:
    """Commit link changes and translate a duplicate name into an HTTP error.

    Args:
        session: Session used for the insert or update.

    Yields:
        Control to execute the write before committing the transaction.

    Raises:
        HTTPException: A link already uses the requested short name (409).
        IntegrityError: A different database constraint was violated.
    """
    try:
        yield
        session.commit()
    except IntegrityError as error:
        session.rollback()
        cause = error.orig
        if (
            isinstance(cause, UniqueViolation)
            and cause.diag.constraint_name == SHORT_NAME_CONSTRAINT
        ):
            raise HTTPException(409, detail="Short name already exists") from error
        raise


def validate_link_range(bounds: tuple[int, int]) -> tuple[int, int]:
    """Validate the ordering of an inclusive start and exclusive end.

    Args:
        bounds: Start and end offsets parsed from the range query parameter.

    Returns:
        The validated pair of offsets.

    Raises:
        ValueError: The end offset is smaller than the start offset.
    """
    start, end = bounds
    if end < start:
        raise ValueError("Range end must be greater than or equal to its start")
    return bounds


LinkOffset = Annotated[int, Field(strict=True, ge=0, le=2**63 - 1)]
link_range = TypeAdapter(
    Annotated[tuple[LinkOffset, LinkOffset], AfterValidator(validate_link_range)]
)


def parse_link_range(
    range_: Annotated[
        str | None,
        Query(alias="range", description="JSON offsets with an exclusive end."),
    ] = None,
) -> tuple[int, int] | None:
    """Parse the optional range query parameter as two integer offsets.

    Args:
        range_: JSON text supplied in the range query parameter.

    Returns:
        The start and end offsets, or None if the parameter was omitted.

    Raises:
        RequestValidationError: The parameter is an invalid range.
    """
    if range_ is None:
        return None
    try:
        return link_range.validate_json(range_)
    except ValidationError as error:
        details = error.errors(
            include_context=False, include_input=False, include_url=False
        )
        for detail in details:
            detail["loc"] = ("query", "range", *detail["loc"])
        raise RequestValidationError(details) from error
