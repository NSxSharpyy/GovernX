"""Read-only dashboard APIs for current compliance posture."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session, joinedload

from app.api.validation import SafeValidationRoute
from app.db.session import get_db
from app.models.models import (
    Asset,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
)
from app.models.schemas import (
    FindingOut,
    FindingsPage,
    PillarSummary,
)
from app.services.queries import (
    latest_raw_check_ids_statement,
)


router = APIRouter(
    tags=["Dashboard"],
    route_class=SafeValidationRoute,
)


# ==========================================================
# Pillar aggregation endpoint
# ==========================================================


@router.get(
    "/pillars",
    response_model=list[PillarSummary],
    summary="Get current NIST pillar compliance summaries",
)
def get_pillars(
    db: Annotated[Session, Depends(get_db)],
) -> list[PillarSummary]:
    """Aggregate the latest compliance checks by NIST function."""

    statement = (
        select(
            NISTSubcategory.function.label("function"),
            func.sum(
                case(
                    (RawCheck.status == CheckStatus.PASS, 1),
                    else_=0,
                )
            ).label("pass_count"),
            func.sum(
                case(
                    (RawCheck.status == CheckStatus.FAIL, 1),
                    else_=0,
                )
            ).label("fail_count"),
            func.sum(
                case(
                    (
                        RawCheck.status
                        == CheckStatus.NOT_APPLICABLE,
                        1,
                    ),
                    else_=0,
                )
            ).label("not_applicable_count"),
            func.sum(
                case(
                    (RawCheck.status == CheckStatus.ERROR, 1),
                    else_=0,
                )
            ).label("error_count"),
            func.count(RawCheck.id).label("total"),
        )
        .select_from(RawCheck)
        .join(
            NISTSubcategory,
            RawCheck.subcategory_id == NISTSubcategory.id,
        )
        .where(
            RawCheck.id.in_(
                latest_raw_check_ids_statement()
            )
        )
        .group_by(NISTSubcategory.function)
        .order_by(NISTSubcategory.function)
    )

    rows = db.execute(statement).all()

    summaries = []

    for row in rows:
        scoreable = row.pass_count + row.fail_count

        pass_rate = (
            round(row.pass_count / scoreable * 100, 1)
            if scoreable
            else 0.0
        )

        summaries.append(
            PillarSummary(
                function=row.function,
                pass_count=row.pass_count,
                fail_count=row.fail_count,
                not_applicable_count=row.not_applicable_count,
                error_count=row.error_count,
                total=row.total,
                pass_rate=pass_rate,
            )
        )

    return summaries


# ==========================================================
# Findings endpoint
# ==========================================================


@router.get(
    "/findings",
    response_model=FindingsPage,
    summary="Get current compliance findings",
)
def get_findings(
    db: Annotated[Session, Depends(get_db)],
    status: CheckStatus | None = Query(
        default=None,
        description="Filter by compliance check status.",
    ),
    function: str | None = Query(
        default=None,
        min_length=1,
        max_length=50,
        description="Filter by NIST function.",
    ),
    asset_external_id: str | None = Query(
        default=None,
        min_length=1,
        max_length=255,
        description="Filter by external asset identifier.",
    ),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
) -> FindingsPage:
    """Return filtered and paginated current findings."""

    statement = (
        select(RawCheck)
        .join(
            Asset,
            RawCheck.asset_id == Asset.id,
        )
        .join(
            NISTSubcategory,
            RawCheck.subcategory_id == NISTSubcategory.id,
        )
        .where(
            RawCheck.id.in_(
                latest_raw_check_ids_statement()
            )
        )
    )

    if status is not None:
        statement = statement.where(
            RawCheck.status == status
        )

    if function is not None:
        statement = statement.where(
            NISTSubcategory.function == function
        )

    if asset_external_id is not None:
        statement = statement.where(
            Asset.external_id == asset_external_id
        )

    count_statement = select(func.count()).select_from(
        statement.subquery()
    )

    total = db.scalar(count_statement) or 0

    page_statement = (
        statement
        .options(
            joinedload(RawCheck.asset),
            joinedload(RawCheck.subcategory),
        )
        .order_by(
            RawCheck.checked_at.desc(),
            RawCheck.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    )

    rows = db.scalars(page_statement).all()

    results = [
        FindingOut(
            id=check.id,
            asset_name=check.asset.name,
            asset_external_id=check.asset.external_id,
            asset_type=check.asset.asset_type,
            nist_code=check.subcategory.code,
            nist_function=check.subcategory.function,
            status=check.status,
            details=check.details,
            checked_at=check.checked_at,
        )
        for check in rows
    ]

    return FindingsPage(
        total=total,
        limit=limit,
        offset=offset,
        results=results,
    )
