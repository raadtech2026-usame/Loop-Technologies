"""Shared pagination schemas and helpers."""

from pydantic import BaseModel, Field


class PaginatedResponse[T](BaseModel):
    """Consistent paginated list response."""

    items: list[T]
    total: int
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)
