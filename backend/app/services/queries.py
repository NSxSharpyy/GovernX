"""Shared database queries for current compliance status."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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


def latest_raw_check_ids_statement():
    """Return a SQL statement selecting only current check IDs."""

    ranked = latest_raw_checks_subquery()

    return select(ranked.c.check_id).where(
        ranked.c.row_rank == 1
    )


def latest_raw_check_ids(db: Session) -> list[int]:
    """Return the latest check IDs for reusable service operations."""

    return list(
        db.scalars(
            latest_raw_check_ids_statement()
        ).all()
    )
