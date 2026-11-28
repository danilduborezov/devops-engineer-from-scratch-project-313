import os
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from sqlite3 import SQLITE_CONSTRAINT_UNIQUE
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from psycopg.errors import UniqueViolation
from pydantic import (
    AnyHttpUrl,
    BaseModel,
    StringConstraints,
    TypeAdapter,
    field_validator,
)
from sqlalchemy import (
    Column,
    DateTime,
    Text,
    UniqueConstraint,
    delete,
    func,
    insert,
    update,
)
from sqlalchemy.exc import IntegrityError
from sqlmodel import Field, Session, SQLModel, select

from database import get_session

router = APIRouter()
SHORT_NAME_CONSTRAINT = "uq_links_short_name"
http_url = TypeAdapter(AnyHttpUrl)
DatabaseSession = Annotated[Session, Depends(get_session)]


class Link(SQLModel, table=True):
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
    original_url: str
    short_name: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,128}$")]

    @field_validator("original_url")
    @classmethod
    def validate_original_url(cls, value: str) -> str:
        if (
            not value.lower().startswith(("http://", "https://"))
            or not value.isprintable()
            or " " in value
        ):
            raise ValueError("Expected an absolute HTTP or HTTPS URL")
        http_url.validate_python(value)
        return value


class LinkResponse(BaseModel):
    id: int
    original_url: str
    short_name: str
    short_url: str


def link_response(link: Link, request: Request) -> LinkResponse:
    base_url = os.getenv("APP_BASE_URL") or os.getenv("RENDER_EXTERNAL_URL")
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


@router.get("/api/links")
def list_links(request: Request, session: DatabaseSession) -> list[LinkResponse]:
    links = session.exec(select(Link).order_by(Link.id)).all()
    return [link_response(link, request) for link in links]


@router.post("/api/links", status_code=201)
def create_link(
    data: LinkPayload, request: Request, session: DatabaseSession
) -> LinkResponse:
    with link_transaction(session):
        statement = insert(Link).values(**data.model_dump()).returning(Link)
        link = session.scalars(statement).one()
        return link_response(link, request)


@router.get("/api/links/{link_id}")
def get_link(link_id: int, request: Request, session: DatabaseSession) -> LinkResponse:
    link = session.get(Link, link_id)
    if link is None:
        raise HTTPException(404, detail="Link not found")
    return link_response(link, request)


@router.put("/api/links/{link_id}")
def update_link(
    link_id: int, data: LinkPayload, request: Request, session: DatabaseSession
) -> LinkResponse:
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
    statement = delete(Link).where(Link.id == link_id).returning(Link.id)
    if session.scalars(statement).one_or_none() is None:
        raise HTTPException(404, detail="Link not found")
    session.commit()
    return Response(status_code=204)


@router.get("/r/{short_name}", status_code=302, response_class=RedirectResponse)
def redirect_link(short_name: str, session: DatabaseSession) -> RedirectResponse:
    link = session.exec(select(Link).where(Link.short_name == short_name)).one_or_none()
    if link is None:
        raise HTTPException(404, detail="Link not found")
    return RedirectResponse(link.original_url, status_code=302)
