"""Shared Pydantic response schemas."""

from pydantic import BaseModel


class ErrorResponse(BaseModel):
    """Standard error envelope returned by the central exception handler."""

    success: bool = False
    code: str
    message: str
