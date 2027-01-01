"""Configuration drift detection API for GovernX."""

import logging

from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Path,
    status,
)

from fastapi.responses import Response

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.validation import SafeValidationRoute
from app.db.session import get_db

from app.models.schemas import (
    DriftResponse,
)

from app.services.drift_detector import (
    ScanNotFoundError,
    detect_drift,
)


logger = logging.getLogger(__name__)


router = APIRouter(
    tags=["Drift"],
    route_class=SafeValidationRoute,
)


# ==========================================================
# Scan identifier constraints
# ==========================================================


# ScanHistory.id uses a SQLAlchemy Integer column.
# PostgreSQL INTEGER supports signed 32-bit values.
MAX_SCAN_ID = 2_147_483_647


# ==========================================================
# Configuration drift endpoint
# ==========================================================


@router.get(
    "/drift/{scan_id}",
    response_model=DriftResponse,
    summary="Retrieve configuration drift for a scan",
    description=(
        "Compare the requested scan with its immediate "
        "predecessor in global scan history. "
        "Return compliance status changes for matching "
        "asset and NIST subcategory pairs."
    ),
    responses={
        404: {
            "description": "Requested scan does not exist",
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["detail"],
                        "properties": {
                            "detail": {
                                "type": "string",
                            },
                        },
                    },
                },
            },
        },
        422: {
            "description": "Invalid scan identifier",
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
                                "maxItems": 50,
                                "items": {
                                    "type": "object",
                                    "additionalProperties": False,
                                    "required": [
                                        "type",
                                        "loc",
                                        "msg",
                                    ],
                                    "properties": {
                                        "type": {
                                            "type": "string",
                                        },
                                        "loc": {
                                            "type": "array",
                                            "items": {
                                                "anyOf": [
                                                    {"type": "string"},
                                                    {"type": "integer"},
                                                ],
                                            },
                                        },
                                        "msg": {
                                            "type": "string",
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
            "description": "Internal drift retrieval failure",
            "content": {
                "application/json": {
                    "schema": {
                        "type": "object",
                        "required": ["detail"],
                        "properties": {
                            "detail": {
                                "type": "string",
                            },
                        },
                    },
                },
            },
        },
    },
)
def get_drift(
    scan_id: Annotated[
        int,
        Path(
            gt=0,
            le=MAX_SCAN_ID,
            description="Database identifier of the scan.",
        ),
    ],
    db: Annotated[
        Session,
        Depends(get_db),
    ],
) -> Response:
    """Retrieve validated configuration drift events."""

    try:
        records = detect_drift(
            db,
            scan_id,
        )

        response = DriftResponse(
            scan_id=scan_id,
            total_changes=len(records),
            newly_failed_count=sum(
                record["drift_type"] == "newly_failed"
                for record in records
            ),
            events=records,
        )

        return Response(
            content=response.model_dump_json(),
            media_type="application/json",
        )

    except ScanNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Requested scan does not exist.",
        ) from None

    except SQLAlchemyError:
        logger.error(
            "Database operation failed during drift retrieval."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve configuration drift.",
        ) from None

    except Exception:
        logger.error(
            "Unexpected internal drift retrieval failure."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve configuration drift.",
        ) from None
