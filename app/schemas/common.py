"""Shared Pydantic schemas (pagination envelope)."""

from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T")


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated list envelope returned by list endpoints."""

    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int