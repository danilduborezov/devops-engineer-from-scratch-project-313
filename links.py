"""Define short-link models, CRUD endpoints, and the public redirect route."""

import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from sqlite3 import SQLITE_CONSTRAINT_UNIQUE
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import RedirectResponse
from psycopg.errors import UniqueViolation
from pydantic import (
    AfterValidator,
    AnyHttpUrl,
    BaseModel,
    StringConstraints,
    TypeAdapter,
    ValidationError,
    field_validator,
)
from pydantic import Field as PydanticField
from sqlalchemy import (
    Column,
    DateTime,
    Text,
    UniqueConstraint,
    delete,
    func,
    insert,
    true,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased
from sqlmodel import Field, Session, SQLModel, select

from database import get_session

router = APIRouter()
SHORT_NAME_CONSTRAINT = "uq_links_short_name"
http_url = TypeAdapter(AnyHttpUrl)
DatabaseSession = Annotated[Session, Depends(get_session)]


class Link(SQLModel, table=True):
    """A short link stored in the database.

    Attributes:
        id: Database-generated primary key.
        original_url: Destination URL supplied when creating or editing the link.
        short_name: Unique name used in the redirect path.
        created_at: Timestamp assigned by the database on insertion.
    """

    __tablename__ = "links"
    __table_args__ = (UniqueConstraint("short_name", name=SHORT_NAME_CONSTRAINT),)

    id: int | None = Field(default=None, primary_key=True)
    original_url: str = Field(sa_column=Column(Text, nullable=False))
    short_name: str = Field(max_length=128)
    created_at: datetime | None = Field(
        default=None,
        sa_column=Column(
            DateTime(timezone=True), nullable=False, server_default=func.now()
        ),
    )


class LinkPayload(BaseModel):
    """Fields accepted when creating or replacing a short link.

    Attributes:
        original_url: Absolute HTTP or HTTPS destination URL.
        short_name: Redirect name with 1 to 128 ASCII letters, digits, hyphens,
            or underscores.
    """

    original_url: str
    short_name: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]

    @field_validator("original_url")
    @classmethod
    def validate_original_url(cls, value: str) -> str:
        """Validate the destination without rewriting it.

        Args:
            value: Destination URL submitted by the client.

        Returns:
            The original string, preserving its spelling for the redirect.

        Raises:
            ValueError: The URL is invalid, uses an unsupported scheme, or
                contains literal spaces or nonprintable characters.
        """
        if (
            not value.lower().startswith(("http://", "https://"))
            or not value.isprintable()
            or " " in value
        ):
            raise ValueError("Expected an absolute HTTP or HTTPS URL")
        http_url.validate_python(value)
        return value


class LinkResponse(BaseModel):
    """The public representation of a stored short link.

    Attributes:
        id: Identifier used by the CRUD endpoints.
        original_url: Destination returned by the redirect.
        short_name: Name used to look up the redirect.
        short_url: Absolute URL clients can use to follow the redirect.
    """

    id: int
    original_url: str
    short_name: str
    short_url: str


def link_response(link: Link, request: Request) -> LinkResponse:
    """Build the public representation and resolve its absolute short URL.

    Args:
        link: Stored link with a database-assigned ID.
        request: Incoming request used as the fallback URL base.

    Returns:
        A link response using BASE_URL, APP_BASE_URL, RENDER_EXTERNAL_URL,
        or the request URL base, in that order.
    """
    base_url = (
        os.getenv("BASE_URL")
        or os.getenv("APP_BASE_URL")
        or os.getenv("RENDER_EXTERNAL_URL")
    )
    if base_url:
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
        ) or getattr(cause, "sqlite_errorcode", None) == SQLITE_CONSTRAINT_UNIQUE:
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


LinkOffset = Annotated[int, PydanticField(strict=True, ge=0, le=2**63 - 1)]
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


@router.get(
    "/api/links",
    responses={200: {"headers": {"Content-Range": {"schema": {"type": "string"}}}}},
)
def list_links(
    request: Request,
    response: Response,
    session: DatabaseSession,
    range_: Annotated[tuple[int, int] | None, Depends(parse_link_range)],
) -> list[LinkResponse]:
    """List short links in ascending ID order with a Content-Range header.

    Args:
        request: Incoming request used to build the short URLs.
        response: Outgoing response to which the pagination header is added.
        session: Database session for the lookup.
        range_: Optional zero-based offsets with an exclusive end.

    Returns:
        The requested page of links or the full collection when no range is set.
    """
    query = select(Link).order_by(Link.id)
    if range_ is None:
        start = 0
        links = session.exec(query).all()
        total = len(links)
    else:
        start, end = range_
        page = query.offset(start).limit(end - start).subquery()
        page_link = aliased(Link, page)
        count = select(func.count().label("total")).select_from(Link).subquery()
        # Read the count and page in one database snapshot, even for empty pages.
        statement = (
            select(page_link, count.c.total)
            .select_from(count)
            .outerjoin(page, true())
            .order_by(page_link.id)
        )
        rows = session.exec(statement).all()
        total = rows[0].total
        links = [link for link, _ in rows if link is not None]

    bounds = f"{start}-{start + len(links)}" if links else "*"
    response.headers["Content-Range"] = f"links {bounds}/{total}"
    return [link_response(link, request) for link in links]


@router.post("/api/links", status_code=201)
def create_link(
    data: LinkPayload, request: Request, session: DatabaseSession
) -> LinkResponse:
    """Create a short link and return it with HTTP 201.

    Args:
        data: Validated destination URL and short name.
        request: Incoming request used to build the short URL.
        session: Database session for the insert.

    Returns:
        The created link, including its generated ID and public short URL.

    Raises:
        HTTPException: A link already uses the requested short name (409).
    """
    with link_transaction(session):
        statement = insert(Link).values(**data.model_dump()).returning(Link)
        link = session.scalars(statement).one()
        return link_response(link, request)


@router.get("/api/links/{link_id}")
def get_link(link_id: int, request: Request, session: DatabaseSession) -> LinkResponse:
    """Fetch a stored short link by ID.

    Args:
        link_id: Database ID of the requested link.
        request: Incoming request used to build the short URL.
        session: Database session for the lookup.

    Returns:
        The requested link with its public short URL.

    Raises:
        HTTPException: No link has the requested ID (404).
    """
    link = session.get(Link, link_id)
    if link is None:
        raise HTTPException(404, detail="Link not found")
    return link_response(link, request)


@router.put("/api/links/{link_id}")
def update_link(
    link_id: int, data: LinkPayload, request: Request, session: DatabaseSession
) -> LinkResponse:
    """Replace the destination and short name of an existing link.

    Args:
        link_id: Database ID of the link to update.
        data: Validated replacement destination and short name.
        request: Incoming request used to build the short URL.
        session: Database session for the update.

    Returns:
        The updated link with the same ID and a refreshed short URL.

    Raises:
        HTTPException: No link has the requested ID (404), or another link
            already uses the requested short name (409).
    """
    with link_transaction(session):
        statement = (
            update(Link)
            .where(Link.id == link_id)
            .values(**data.model_dump())
            .returning(Link)
        )
        link = session.scalars(statement).one_or_none()
        if link is None:
            raise HTTPException(404, detail="Link not found")
        return link_response(link, request)


@router.delete("/api/links/{link_id}", status_code=204)
def delete_link(link_id: int, session: DatabaseSession) -> Response:
    """Delete a short link by ID.

    Args:
        link_id: Database ID of the link to delete.
        session: Database session for the deletion.

    Returns:
        An empty HTTP 204 response after the deletion is committed.

    Raises:
        HTTPException: No link has the requested ID (404).
    """
    statement = delete(Link).where(Link.id == link_id).returning(Link.id)
    if session.scalars(statement).one_or_none() is None:
        raise HTTPException(404, detail="Link not found")
    session.commit()
    return Response(status_code=204)


@router.get("/r/{short_name}", status_code=302, response_class=RedirectResponse)
def redirect_link(short_name: str, session: DatabaseSession) -> RedirectResponse:
    """Redirect a short name to its stored destination.

    Args:
        short_name: Unique name from the redirect path.
        session: Database session for the lookup.

    Returns:
        An HTTP 302 response with the destination in the Location header.

    Raises:
        HTTPException: No link has the requested short name (404).
    """
    link = session.exec(select(Link).where(Link.short_name == short_name)).one_or_none()
    if link is None:
        raise HTTPException(404, detail="Link not found")
    return RedirectResponse(link.original_url, status_code=302)
