"""Read-only dashboard APIs for current compliance posture."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select, true
from sqlalchemy.orm import Session

from app.api.validation import SafeValidationRoute
from app.db.session import engine, get_db
from app.services.pillars_cache import pillars_cache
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

    bind = db.get_bind()

    cache_enabled = (
        bind is engine
        and not db.in_transaction()
        and not db.new
        and not db.dirty
        and not db.deleted
    )

    generation = None

    if cache_enabled:
        cached, generation = pillars_cache.lookup(bind)

        if cached is not None:
            return cached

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
                latest_raw_check_ids_statement(db)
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

    if cache_enabled:
        pillars_cache.store(
            bind,
            summaries,
            generation,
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

    dialect = db.get_bind().dialect.name

    latest = latest_raw_check_ids_statement(db).cte(
        "latest_checks"
    )

    if dialect in {"sqlite", "postgresql"}:
        latest = latest.prefix_with(
            "MATERIALIZED",
            dialect=dialect,
        )

    matching_statement = (
        select(
            RawCheck.id.label("check_id"),
            RawCheck.checked_at.label("checked_at"),
        )
        .select_from(latest)
        .join(
            RawCheck,
            RawCheck.id == latest.c.check_id,
        )
        .join(
            Asset,
            RawCheck.asset_id == Asset.id,
        )
        .join(
            NISTSubcategory,
            RawCheck.subcategory_id == NISTSubcategory.id,
        )
    )

    if status is not None:
        matching_statement = matching_statement.where(
            RawCheck.status == status
        )

    if function is not None:
        matching_statement = matching_statement.where(
            NISTSubcategory.function == function
        )

    if asset_external_id is not None:
        matching_statement = matching_statement.where(
            Asset.external_id == asset_external_id
        )

    matching = matching_statement.cte(
        "matching_checks"
    )

    if dialect in {"sqlite", "postgresql"}:
        matching = matching.prefix_with(
            "MATERIALIZED",
            dialect=dialect,
        )

    totals = (
        select(
            func.count().label("total")
        )
        .select_from(matching)
        .cte("finding_totals")
    )

    page = (
        select(
            matching.c.check_id,
            matching.c.checked_at,
        )
        .order_by(
            matching.c.checked_at.desc(),
            matching.c.check_id.desc(),
        )
        .offset(offset)
        .limit(limit)
        .cte("finding_page")
    )

    statement = (
        select(
            totals.c.total,
            RawCheck.id.label("check_id"),
            Asset.name.label("asset_name"),
            Asset.external_id.label("asset_external_id"),
            Asset.asset_type.label("asset_type"),
            NISTSubcategory.code.label("nist_code"),
            NISTSubcategory.function.label("nist_function"),
            RawCheck.status.label("status"),
            RawCheck.details.label("details"),
            RawCheck.checked_at.label("checked_at"),
        )
        .select_from(totals)
        .outerjoin(page, true())
        .outerjoin(
            RawCheck,
            RawCheck.id == page.c.check_id,
        )
        .outerjoin(
            Asset,
            RawCheck.asset_id == Asset.id,
        )
        .outerjoin(
            NISTSubcategory,
            RawCheck.subcategory_id == NISTSubcategory.id,
        )
        .order_by(
            page.c.checked_at.desc(),
            page.c.check_id.desc(),
        )
    )

    rows = db.execute(statement).all()

    total = rows[0].total if rows else 0

    results = [
        FindingOut(
            id=row.check_id,
            asset_name=row.asset_name,
            asset_external_id=row.asset_external_id,
            asset_type=row.asset_type,
            nist_code=row.nist_code,
            nist_function=row.nist_function,
            status=row.status,
            details=row.details,
            checked_at=row.checked_at,
        )
        for row in rows
        if row.check_id is not None
    ]

    return FindingsPage(
        total=total,
        limit=limit,
        offset=offset,
        results=results,
    )
