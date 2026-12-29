"""Pairwise configuration drift detection for GovernX."""

from typing import Literal, TypedDict

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.models.models import (
    Asset,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
    ScanHistory,
)


# ==========================================================
# Drift classifications and service contracts
# ==========================================================


DriftType = Literal[
    "newly_failed",
    "improved",
    "changed",
]


class DriftEventRecord(TypedDict):
    """Represent one detected compliance status transition."""

    asset_id: int
    asset_name: str
    nist_code: str
    nist_function: str
    previous_status: str
    current_status: str
    drift_type: DriftType


class ScanNotFoundError(ValueError):
    """Raised when the requested scan does not exist."""

    pass


# ==========================================================
# Previous scan resolution
# ==========================================================


def get_previous_scan(
    db: Session,
    scan: ScanHistory,
) -> ScanHistory | None:
    """Find the immediate predecessor in global scan history."""

    statement = (
        select(ScanHistory)
        .where(
            or_(
                ScanHistory.received_at < scan.received_at,
                and_(
                    ScanHistory.received_at == scan.received_at,
                    ScanHistory.id < scan.id,
                ),
            )
        )
        .order_by(
            ScanHistory.received_at.desc(),
            ScanHistory.id.desc(),
        )
        .limit(1)
    )

    return db.scalars(statement).first()


# ==========================================================
# Deterministic check ranking
# ==========================================================


def latest_scan_checks_subquery(
    scan_id: int,
    alias_name: str,
):
    """Rank checks within one scan by asset and subcategory."""

    return (
        select(
            RawCheck.asset_id.label("asset_id"),
            RawCheck.subcategory_id.label("subcategory_id"),
            RawCheck.status.label("check_status"),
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
        .where(
            RawCheck.scan_id == scan_id
        )
        .subquery(alias_name)
    )


# ==========================================================
# Status transition classification
# ==========================================================


def classify_transition(
    previous_status: CheckStatus,
    current_status: CheckStatus,
) -> DriftType | None:
    """Classify a transition between two compliance statuses."""

    if previous_status == current_status:
        return None

    if (
        previous_status == CheckStatus.PASS
        and current_status == CheckStatus.FAIL
    ):
        return "newly_failed"

    if (
        previous_status == CheckStatus.FAIL
        and current_status == CheckStatus.PASS
    ):
        return "improved"

    return "changed"


# ==========================================================
# Pairwise drift detection
# ==========================================================


def detect_drift(
    db: Session,
    scan_id: int,
) -> list[DriftEventRecord]:
    """Compare a scan with its immediate global predecessor.

    Only matching asset/subcategory pairs are compared.

    Duplicate checks are resolved using checked_at and id,
    with the most recent check representing each pair.

    This service does not persist or modify database records.
    """

    scan = db.get(
        ScanHistory,
        scan_id,
    )

    if scan is None:
        raise ScanNotFoundError(
            f"No scan found with id={scan_id}"
        )

    previous_scan = get_previous_scan(
        db,
        scan,
    )

    if previous_scan is None:
        return []

    current = latest_scan_checks_subquery(
        scan.id,
        "current_ranked_checks",
    )

    previous = latest_scan_checks_subquery(
        previous_scan.id,
        "previous_ranked_checks",
    )

    statement = (
        select(
            current.c.asset_id.label("asset_id"),
            Asset.name.label("asset_name"),
            NISTSubcategory.code.label("nist_code"),
            NISTSubcategory.function.label("nist_function"),
            previous.c.check_status.label("previous_status"),
            current.c.check_status.label("current_status"),
        )
        .select_from(current)
        .join(
            previous,
            and_(
                current.c.asset_id == previous.c.asset_id,
                current.c.subcategory_id
                == previous.c.subcategory_id,
            ),
        )
        .join(
            Asset,
            Asset.id == current.c.asset_id,
        )
        .join(
            NISTSubcategory,
            NISTSubcategory.id == current.c.subcategory_id,
        )
        .where(
            current.c.row_rank == 1,
            previous.c.row_rank == 1,
            current.c.check_status != previous.c.check_status,
        )
        .order_by(
            current.c.asset_id.asc(),
            NISTSubcategory.code.asc(),
            current.c.subcategory_id.asc(),
        )
    )

    records = db.execute(statement).all()

    events: list[DriftEventRecord] = []

    for record in records:

        previous_status = CheckStatus(
            record.previous_status
        )

        current_status = CheckStatus(
            record.current_status
        )

        drift_type = classify_transition(
            previous_status,
            current_status,
        )

        if drift_type is None:
            continue

        events.append({
            "asset_id": record.asset_id,
            "asset_name": record.asset_name,
            "nist_code": record.nist_code,
            "nist_function": record.nist_function,
            "previous_status": previous_status.value,
            "current_status": current_status.value,
            "drift_type": drift_type,
        })

    return events
