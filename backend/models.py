"""Define the stored link and the API request and response models."""

from datetime import datetime
from typing import Annotated

from pydantic import (
    AnyHttpUrl,
    BaseModel,
    StringConstraints,
    TypeAdapter,
    field_validator,
)
from sqlalchemy import Column, DateTime, Text, UniqueConstraint, func
from sqlmodel import Field, SQLModel

SHORT_NAME_CONSTRAINT = "uq_links_short_name"
http_url = TypeAdapter(AnyHttpUrl)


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
