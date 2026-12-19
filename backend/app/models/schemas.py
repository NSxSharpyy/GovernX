"""Pydantic response schemas for the GovernX Backend API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """Response schema for the backend health-check endpoint."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    status: Literal["ok"] = Field(
        description="Current health status of the backend API.",
        examples=["ok"],
    )

    app_name: str = Field(
        min_length=1,
        description="Name of the backend application.",
        examples=["GovernX Backend API"],
    )

    version: str = Field(
        min_length=1,
        description="Current version of the backend application.",
        examples=["0.1.0"],
    )
