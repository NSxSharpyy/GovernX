"""Read-only maturity gap analysis API for GovernX."""

import logging

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.validation import SafeValidationRoute
from app.db.session import get_db
from app.models.schemas import GapEntry
from app.services.gap_analyzer import analyze_gaps


logger = logging.getLogger(__name__)


router = APIRouter(
    tags=["Gap Analysis"],
    route_class=SafeValidationRoute,
)


@router.get(
    "/gaps",
    response_model=list[GapEntry],
    status_code=status.HTTP_200_OK,
    summary="Get current NIST maturity gaps",
    description=(
        "Calculate current maturity gaps for all six "
        "NIST CSF 2.0 functions using the latest scoreable "
        "compliance checks and seeded target profiles. "
        "Results are sorted by descending gap, with "
        "unassessed functions placed last. "
        "The temporary maturity scorer produces development "
        "heuristics rather than authoritative NIST assessments."
    ),
    responses={
        500: {
            "description": "Gap analysis could not be completed.",
        },
    },
)
def get_gaps(
    db: Annotated[Session, Depends(get_db)],
) -> list[GapEntry]:
    """Return current maturity gaps for all six NIST functions."""

    try:
        return analyze_gaps(db)

    except Exception:
        logger.error(
            "Gap analysis request failed."
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to calculate maturity gaps.",
        ) from None
