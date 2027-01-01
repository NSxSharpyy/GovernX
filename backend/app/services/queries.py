"""Shared database queries for current compliance status."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.models.models import RawCheck


def latest_raw_checks_subquery():
    """Rank checks by recency for each asset and subcategory."""

    return (
        select(
            RawCheck.id.label("check_id"),
            func.row_number().over(
                partition_by=(
                    RawCheck.asset_id,
                    RawCheck.subcategory_id,
                ),
                order_by=(
                    RawCheck.checked_at.desc(),
                    RawCheck.id.desc(),
                ),
            ).label("row_rank"),
        )
        .subquery("ranked_raw_checks")
    )


def latest_raw_check_ids_statement(
    db: Session | None = None,
):
    """Select the latest check for each asset/subcategory pair.

    PostgreSQL uses native DISTINCT ON with the ordered
    composite index. SQLite retains indexed correlated
    lookups. Both preserve deterministic recency ordering.
    """

    if (
        db is not None
        and db.get_bind().dialect.name == "postgresql"
    ):
        return (
            select(RawCheck.id.label("check_id"))
            .distinct(
                RawCheck.asset_id,
                RawCheck.subcategory_id,
            )
            .order_by(
                RawCheck.asset_id,
                RawCheck.subcategory_id,
                RawCheck.checked_at.desc(),
                RawCheck.id.desc(),
            )
        )

    pairs = (
        select(
            RawCheck.asset_id.label("asset_id"),
            RawCheck.subcategory_id.label("subcategory_id"),
        )
        .distinct()
        .subquery("raw_check_pairs")
    )

    candidate = aliased(RawCheck, name="latest_candidate")

    latest_id = (
        select(candidate.id)
        .where(
            candidate.asset_id == pairs.c.asset_id,
            candidate.subcategory_id == pairs.c.subcategory_id,
        )
        .order_by(
            candidate.checked_at.desc(),
            candidate.id.desc(),
        )
        .limit(1)
        .correlate(pairs)
        .scalar_subquery()
    )

    return select(latest_id.label("check_id")).select_from(pairs)


def latest_raw_check_ids(db: Session) -> list[int]:
    """Return the latest check IDs for reusable service operations."""

    return list(
        db.scalars(
            latest_raw_check_ids_statement(db)
        ).all()
    )
