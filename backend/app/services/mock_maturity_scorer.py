"""Temporary maturity scoring engine for GovernX.

MOCK / TEMPORARY IMPLEMENTATION.

This module implements the scoring contract documented in
docs/scoring-contract.md until Member 2 delivers the
production maturity scoring engine.

The calculated score is a development heuristic and is
not an authoritative NIST CSF maturity assessment.
"""

VALID_STATUSES = frozenset({
    "pass",
    "fail",
    "not_applicable",
    "error",
})

SCOREABLE_STATUSES = frozenset({
    "pass",
    "fail",
})


def compute_maturity_tier(
    check_results: list[dict],
) -> float:
    """Calculate the overall maturity tier for one scan.

    Args:
        check_results: Compliance check dictionaries
            containing status and target_tier.

    Returns:
        A float between 0.0 and 4.0, inclusive.

    Raises:
        TypeError: If the input structure is invalid.
        ValueError: If a status or target tier is invalid.
    """

    if not isinstance(check_results, list):
        raise TypeError(
            "Scoring input must be a list."
        )

    achieved_sum = 0
    target_sum = 0
    max_target_tier = 0

    for check in check_results:

        if not isinstance(check, dict):
            raise TypeError(
                "Each scoring result must be a dictionary."
            )

        check_status = check.get("status")
        target_tier = check.get("target_tier")

        if (
            not isinstance(check_status, str)
            or check_status not in VALID_STATUSES
        ):
            raise ValueError(
                "Invalid compliance check status."
            )

        if (
            type(target_tier) is not int
            or not 1 <= target_tier <= 4
        ):
            raise ValueError(
                "Target tier must be an integer from 1 to 4."
            )

        # Exclude non-scoreable compliance results.
        if check_status not in SCOREABLE_STATUSES:
            continue

        target_sum += target_tier

        max_target_tier = max(
            max_target_tier,
            target_tier,
        )

        if check_status == "pass":
            achieved_sum += target_tier

    # Empty scans or scans without scoreable checks.
    if target_sum == 0:
        return 0.0

    ratio = achieved_sum / target_sum

    maturity_tier = round(
        ratio * max_target_tier,
        2,
    )

    # Enforce the documented scoring range.
    return float(
        min(max(maturity_tier, 0.0), 4.0)
    )
