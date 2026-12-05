"""Define CRUD endpoints for short links and the public redirect route."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import delete, func, insert, true, update
from sqlalchemy.orm import aliased
from sqlmodel import Session, select

from .database import get_session
from .link_http import link_response, link_transaction, parse_link_range
from .models import Link, LinkPayload, LinkResponse

router = APIRouter()
DatabaseSession = Annotated[Session, Depends(get_session)]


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
