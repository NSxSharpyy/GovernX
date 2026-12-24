
"""Transactional scanner result ingestion for GovernX."""

import logging

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.validation import (
    MAX_REPORTED_ERRORS,
    SafeValidationRoute,
)
from app.db.session import get_db

from app.models.models import (
    Asset,
    NISTSubcategory,
    RawCheck,
    ScanHistory,
)

from app.models.schemas import (
    IngestRequest,
    IngestResponse,
    RawCheckInput,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    tags=["Ingestion"],
    route_class=SafeValidationRoute,
)


# ==========================================================
# NIST subcategory resolution
# ==========================================================


def resolve_nist_subcategories(
    db: Session,
    payload: IngestRequest,
) -> dict[str, int]:
    """Resolve every requested NIST code before writing data."""

    requested_codes = {
        check.nist_code
        for check in payload.checks
    }

    statement = select(
        NISTSubcategory.code,
        NISTSubcategory.id,
    ).where(
        NISTSubcategory.code.in_(requested_codes)
    )

    records = db.execute(statement).all()

    resolved_codes = {
        code: subcategory_id
        for code, subcategory_id in records
    }

    missing_codes = (
        requested_codes - resolved_codes.keys()
    )

    if missing_codes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more NIST subcategory codes are unknown.",
        )

    return resolved_codes


# ==========================================================
# Asset metadata validation
# ==========================================================


def validate_asset_metadata(
    asset: Asset,
    check: RawCheckInput,
) -> None:
    """Reject conflicting metadata for an existing asset."""

    if (
        asset.name != check.asset_name
        or asset.asset_type != check.asset_type
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Conflicting metadata for asset identity.",
        )


# ==========================================================
# Asset resolution
# ==========================================================


def resolve_asset(
    db: Session,
    check: RawCheckInput,
    asset_cache: dict[tuple[str, str], Asset],
) -> Asset:
    """Resolve or create an asset using composite identity."""

    identity = (
        check.source_system,
        check.asset_external_id,
    )

    # Reuse assets already resolved within this request.
    cached_asset = asset_cache.get(identity)

    if cached_asset is not None:
        validate_asset_metadata(
            cached_asset,
            check,
        )

        return cached_asset

    # Match both identity components.
    statement = select(Asset).where(
        Asset.source_system == check.source_system,
        Asset.external_id == check.asset_external_id,
    ).limit(2)

    matches = db.scalars(statement).all()

    # Never arbitrarily select an ambiguous asset.
    if len(matches) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ambiguous asset identity.",
        )

    if matches:
        asset = matches[0]

        validate_asset_metadata(
            asset,
            check,
        )

    else:
        asset = Asset(
            external_id=check.asset_external_id,
            name=check.asset_name,
            asset_type=check.asset_type,
            source_system=check.source_system,
        )

        db.add(asset)

        # Obtain the generated asset ID without committing.
        db.flush()

    asset_cache[identity] = asset

    return asset


# ==========================================================
# Transaction rollback
# ==========================================================


def rollback_ingestion(db: Session) -> None:
    """Roll back pending changes without exposing SQL details."""

    try:
        db.rollback()

    except Exception:
        logger.error(
            "Ingestion transaction rollback failed."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process ingestion request.",
        ) from None


# ==========================================================
# Transactional ingestion endpoint
# ==========================================================


@router.post(
    "/ingest",
    response_model=IngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest scanner compliance results",
    responses={
        400: {
            "description": (
                "Unknown NIST subcategory code "
                "or request body parsing failure"
            ),
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["detail"],
                        "properties": {
                            "detail": {"type": "string"},
                        },
                    },
                },
            },
        },
        409: {
            "description": "Asset identity or metadata conflict",
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["detail"],
                        "properties": {
                            "detail": {"type": "string"},
                        },
                    },
                },
            },
        },
        422: {
            "description": "Sanitized request validation errors",
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["detail"],
                        "properties": {
                            "detail": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": MAX_REPORTED_ERRORS,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": [
                                        "type", "loc", "msg"
                                    ],
                                    "properties": {
                                        "type": {
                                            "type": "string"
                                        },
                                        "loc": {
                                            "type": "array",
                                            "minItems": 1,
                                            "maxItems": 4,
                                            "items": {
                                                "anyOf": [
                                                    {"type": "string"},
                                                    {"type": "integer"},
                                                ],
                                            },
                                        },
                                        "msg": {
                                            "type": "string"
                                        },
                                    },
                                },
                            },
                        },
                    },
                },
            },
        },
        500: {
            "description": "Internal ingestion failure",
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["detail"],
                        "properties": {
                            "detail": {"type": "string"},
                        },
                    },
                },
            },
        },
    },
)
def ingest_scan(
    payload: IngestRequest,
    db: Annotated[Session, Depends(get_db)],
) -> IngestResponse:
    """Persist one complete scanner submission atomically."""

    try:
        # Resolve all NIST references before creating records.
        nist_ids = resolve_nist_subcategories(
            db,
            payload,
        )

        # Create one scan history record per submission.
        scan = ScanHistory(
            source=payload.source,
            raw_check_count=0,
        )

        db.add(scan)

        # Generate the scan ID without committing.
        db.flush()

        asset_cache: dict[
            tuple[str, str],
            Asset,
        ] = {}

        # Process every validated compliance check.
        for check in payload.checks:

            asset = resolve_asset(
                db,
                check,
                asset_cache,
            )

            raw_check = RawCheck(
                asset_id=asset.id,
                subcategory_id=nist_ids[check.nist_code],
                scan_id=scan.id,
                status=check.status,
                details=check.details,
            )

            db.add(raw_check)

        # Record the number of accepted checks.
        scan.raw_check_count = len(payload.checks)

        # Force pending database operations to execute.
        db.flush()

        # Validate the response before committing.
        response = IngestResponse(
            scan_id=scan.id,
            raw_check_count=scan.raw_check_count,
            status="ingested",
        )

        # The only transaction commit in this endpoint.
        db.commit()

        return response

    except HTTPException:
        rollback_ingestion(db)
        raise

    except SQLAlchemyError:
        rollback_ingestion(db)

        logger.error(
            "Database operation failed during ingestion."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process ingestion request.",
        ) from None

    except Exception:
        rollback_ingestion(db)

        logger.error(
            "Unexpected internal ingestion failure."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to process ingestion request.",
        ) from None
