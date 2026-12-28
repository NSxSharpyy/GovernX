"""Historical compliance snapshots and risk metrics API."""

import logging

from datetime import datetime, timezone
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    status,
)

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.validation import SafeValidationRoute
from app.db.session import get_db
from app.models.models import RiskMetric, ScanHistory
from app.models.schemas import HistoryEntry, HistoryResponse


logger = logging.getLogger(__name__)


router = APIRouter(
    tags=["History"],
    route_class=SafeValidationRoute,
)


# ==========================================================
# UTC timestamp normalization
# ==========================================================


def normalize_utc(
    value: datetime | None,
) -> datetime | None:
    """Normalize query timestamps to timezone-naive UTC."""

    if value is None:
        return None

    if value.tzinfo is None:
        return value

    return value.astimezone(
        timezone.utc
    ).replace(tzinfo=None)


def serialize_utc(value: datetime) -> datetime:
    """Return an explicitly UTC-aware response timestamp."""

    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)


# ==========================================================
# Historical compliance snapshots
# ==========================================================


@router.get(
    "/history",
    response_model=HistoryResponse,
    summary="Retrieve historical compliance snapshots",
    responses={
        422: {
            "description": "Invalid history query parameters",
        },
        500: {
            "description": "Internal history retrieval failure",
        },
    },
)
def get_history(
    db: Annotated[Session, Depends(get_db)],
    since: Annotated[
        datetime | None,
        Query(
            description=(
                "Include scans received on or after "
                "this UTC timestamp."
            ),
        ),
    ] = None,
    until: Annotated[
        datetime | None,
        Query(
            description=(
                "Include scans received on or before "
                "this UTC timestamp."
            ),
        ),
    ] = None,
    limit: Annotated[
        int,
        Query(ge=1, le=1000),
    ] = 100,
    offset: Annotated[
        int,
        Query(ge=0),
    ] = 0,
) -> HistoryResponse:
    """Return every matching scan in chronological order."""

    # Normalize timestamps to match database storage.
    try:
        since_utc = normalize_utc(since)
        until_utc = normalize_utc(until)

    except (ValueError, OverflowError):
        raise HTTPException(
            status_code=422,
            detail="Invalid history timestamp.",
        ) from None

    # Reject reversed date ranges.
    if (
        since_utc is not None
        and until_utc is not None
        and since_utc > until_utc
    ):
        raise HTTPException(
            status_code=422,
            detail="since must be earlier than or equal to until.",
        )

    filters = []

    if since_utc is not None:
        filters.append(
            ScanHistory.received_at >= since_utc
        )

    if until_utc is not None:
        filters.append(
            ScanHistory.received_at <= until_utc
        )

    try:
        # Count all matching scans before pagination.
        count_statement = (
            select(func.count(ScanHistory.id))
            .where(*filters)
        )

        total = db.scalar(count_statement) or 0

        # Retrieve scans and associated metrics together.
        statement = (
            select(ScanHistory, RiskMetric)
            .outerjoin(
                RiskMetric,
                ScanHistory.id == RiskMetric.scan_id,
            )
            .where(*filters)
            .order_by(
                ScanHistory.received_at.asc(),
                ScanHistory.id.asc(),
            )
            .offset(offset)
            .limit(limit)
        )

        records = db.execute(statement).all()

        results = [
            HistoryEntry(
                scan_id=scan.id,
                source=scan.source,
                received_at=serialize_utc(
                    scan.received_at
                ),
                raw_check_count=scan.raw_check_count,
                maturity_tier=(
                    metric.overall_maturity_tier
                    if metric is not None
                    else None
                ),
                annualized_loss_expectancy=(
                    metric.annualized_loss_expectancy
                    if metric is not None
                    else None
                ),
                value_at_risk=(
                    metric.value_at_risk
                    if metric is not None
                    else None
                ),
            )
            for scan, metric in records
        ]

        return HistoryResponse(
            total=total,
            limit=limit,
            offset=offset,
            results=results,
        )

    except SQLAlchemyError:
        logger.error(
            "Database operation failed during history retrieval."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve historical snapshots.",
        ) from None

    except Exception:
        logger.error(
            "Unexpected internal history retrieval failure."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve historical snapshots.",
        ) from None
