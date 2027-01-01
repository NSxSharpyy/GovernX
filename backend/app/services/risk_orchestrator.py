"""Financial risk orchestration for GovernX ingestion.

Uses the current observed compliance state and existing
configuration drift detection to coordinate risk simulation.

The ingestion endpoint owns the database transaction.
"""

import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.models import (
    Asset,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
)

from app.services.drift_detector import detect_drift
from app.services.mock_risk_simulator import (
    run_risk_simulation,
)

from app.services.queries import (
    latest_raw_check_ids_statement,
)


def get_current_failing_controls(
    db: Session,
) -> list[dict[str, str]]:
    """Return all currently failing asset-control pairs.

    Only the latest observed check for each asset and
    NIST subcategory is considered.

    Historical failures superseded by another status
    are excluded.

    Identical output dictionaries may represent distinct
    affected assets and are intentionally preserved.

    The caller is responsible for flushing pending changes
    before invoking this function.

    This function does not commit, roll back, or modify
    database records.
    """

    statement = (
        select(
            NISTSubcategory.code.label("nist_code"),
            Asset.asset_type.label("asset_type"),
            NISTSubcategory.function.label("function"),
        )
        .select_from(RawCheck)
        .join(
            Asset,
            Asset.id == RawCheck.asset_id,
        )
        .join(
            NISTSubcategory,
            NISTSubcategory.id == RawCheck.subcategory_id,
        )
        .where(
            RawCheck.id.in_(
                latest_raw_check_ids_statement(db)
            ),
            RawCheck.status == CheckStatus.FAIL,
        )
        .order_by(
            RawCheck.asset_id.asc(),
            RawCheck.subcategory_id.asc(),
        )
    )

    rows = db.execute(statement).all()

    return [
        {
            "nist_code": row.nist_code,
            "asset_type": row.asset_type.value,
            "function": row.function,
        }
        for row in rows
    ]


RISK_METRIC_FIELDS = (
    "annualized_loss_expectancy",
    "value_at_risk",
)


def validate_risk_metrics(
    result: dict,
) -> dict[str, float]:
    """Validate the financial risk engine output.

    Reject malformed, missing, unexpected, non-finite,
    negative, or non-numeric financial metrics.

    Return a new dictionary containing normalized floats.
    """

    if not isinstance(result, dict):
        raise TypeError(
            "Risk simulation must return a dictionary."
        )

    if set(result) != set(RISK_METRIC_FIELDS):
        raise ValueError(
            "Risk simulation returned unexpected fields."
        )

    validated = {}

    for field in RISK_METRIC_FIELDS:

        value = result[field]

        if type(value) not in (int, float):
            raise TypeError(
                "Risk metric must be numeric."
            )

        try:
            numeric_value = float(value)

        except (OverflowError, ValueError) as exc:

            raise ValueError(
                "Risk metric cannot be represented."
            ) from exc

        if (
            not math.isfinite(numeric_value)
            or numeric_value < 0.0
        ):
            raise ValueError(
                "Risk metric must be finite and non-negative."
            )

        validated[field] = numeric_value

    return validated


def maybe_recalculate_risk(
    db: Session,
    scan_id: int,
) -> dict[str, float] | None:
    """Recalculate financial risk only for newly failed drift.

    The caller must flush all pending scan and check
    records before invoking this function.

    Return None when no newly_failed event exists.

    Otherwise, invoke the simulator exactly once using
    the current system-wide failing controls and return
    validated financial metrics.

    Exceptions propagate to the ingestion endpoint,
    which owns transaction rollback and error handling.

    This function does not independently persist,
    commit, or roll back database records.
    """

    if type(scan_id) is not int or scan_id <= 0:
        raise ValueError(
            "Scan ID must be a positive integer."
        )

    drift_events = detect_drift(
        db,
        scan_id,
    )

    has_new_failure = any(
        event["drift_type"] == "newly_failed"
        for event in drift_events
    )

    if not has_new_failure:
        return None

    failing_controls = get_current_failing_controls(
        db
    )

    simulation_result = run_risk_simulation(
        failing_controls
    )

    return validate_risk_metrics(
        simulation_result
    )
