"""Current maturity gap analysis for GovernX.

Uses the existing temporary Day 8 maturity scorer.
Results are development heuristics, not authoritative
NIST CSF maturity assessments.
"""

import math

from typing import get_args

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.models import (
    NISTSubcategory,
    RawCheck,
)

from app.models.schemas import (
    GapEntry,
    GapFunction,
)

from app.services.mock_maturity_scorer import (
    SCOREABLE_STATUSES,
    VALID_STATUSES,
    compute_maturity_tier,
)

from app.services.queries import (
    latest_raw_check_ids_statement,
)


NIST_FUNCTIONS = get_args(GapFunction)

FUNCTION_ORDER = {
    function: index
    for index, function in enumerate(NIST_FUNCTIONS)
}


def load_gap_inputs(
    db: Session,
) -> tuple[dict[str, float], dict[str, list[dict]]]:
    """Load targets and latest checks in one SQL statement."""

    target_profiles = {
        function: {}
        for function in NIST_FUNCTIONS
    }

    grouped_checks = {
        function: []
        for function in NIST_FUNCTIONS
    }

    # Aggregate latest checks before joining target profiles.
    latest_counts = (
        select(
            RawCheck.subcategory_id.label("subcategory_id"),
            RawCheck.status.label("check_status"),
            func.count(RawCheck.id).label("check_count"),
        )
        .where(
            RawCheck.id.in_(
                latest_raw_check_ids_statement(db)
            )
        )
        .group_by(
            RawCheck.subcategory_id,
            RawCheck.status,
        )
        .subquery("latest_check_counts")
    )

    statement = (
        select(
            NISTSubcategory.id,
            NISTSubcategory.function,
            NISTSubcategory.target_tier,
            latest_counts.c.check_status,
            latest_counts.c.check_count,
        )
        .select_from(NISTSubcategory)
        .outerjoin(
            latest_counts,
            latest_counts.c.subcategory_id
            == NISTSubcategory.id,
        )
    )

    for (
        subcategory_id,
        function,
        target_tier,
        check_status,
        check_count,
    ) in db.execute(statement):

        if function not in FUNCTION_ORDER:
            raise ValueError(
                "Unsupported NIST function."
            )

        if (
            type(target_tier) is not int
            or not 1 <= target_tier <= 4
        ):
            raise ValueError(
                "Invalid compliance target tier."
            )

        target_profiles[function][
            subcategory_id
        ] = target_tier

        if check_status is None:
            continue

        status_value = check_status.value

        if status_value not in VALID_STATUSES:
            raise ValueError(
                "Invalid compliance check status."
            )

        if status_value not in SCOREABLE_STATUSES:
            continue

        grouped_checks[function].extend(
            {
                "status": status_value,
                "target_tier": target_tier,
            }
            for _ in range(check_count)
        )

    targets = {}

    for function, profile in target_profiles.items():
        if profile:
            targets[function] = round(
                sum(profile.values()) / len(profile),
                2,
            )

    return targets, grouped_checks


def validate_maturity_score(score: float) -> float:
    """Reject invalid scoring engine outputs."""

    if (
        type(score) is not float
        or not math.isfinite(score)
        or not 0.0 <= score <= 4.0
    ):
        raise ValueError(
            "Scoring engine returned an invalid maturity tier."
        )

    return round(score, 2)


def gap_sort_key(
    entry: GapEntry,
) -> tuple[bool, float, int]:
    """Sort assessed gaps descending and unassessed last."""

    return (
        entry.gap is None,
        -entry.gap if entry.gap is not None else 0.0,
        FUNCTION_ORDER[entry.function],
    )


def analyze_gaps(db: Session) -> list[GapEntry]:
    """Calculate current maturity gaps for all six functions.

    Target maturity is averaged independently from seeded
    subcategories. Current maturity uses only the latest
    scoreable result for each asset and subcategory.

    This service does not modify or commit database records.
    """

    targets, current_checks = load_gap_inputs(db)

    results = []

    for function in NIST_FUNCTIONS:

        target_tier = targets.get(function)
        checks = current_checks[function]
        checks_considered = len(checks)

        current_tier = None
        gap = None

        if checks_considered:

            if target_tier is None:
                raise ValueError(
                    "Target profile missing for assessed function."
                )

            current_tier = validate_maturity_score(
                compute_maturity_tier(checks)
            )

            gap = round(
                target_tier - current_tier,
                2,
            )

            # Normalize negative zero for JSON consistency.
            if gap == 0.0:
                gap = 0.0

        results.append(
            GapEntry(
                function=function,
                current_tier=current_tier,
                target_tier=target_tier,
                gap=gap,
                checks_considered=checks_considered,
            )
        )

    return sorted(
        results,
        key=gap_sort_key,
    )
