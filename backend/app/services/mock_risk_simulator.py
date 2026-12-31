"""Temporary Monte Carlo financial risk simulator.

MOCK / TEMPORARY IMPLEMENTATION.

Implements the Day 12 risk simulation integration contract
until Member 4 delivers the production financial risk engine.

All financial estimates are synthetic development values
and must not be treated as validated financial assessments.
"""

import math
import random

from statistics import mean


DEFAULT_SEED = 42
DEFAULT_TRIALS = 1000

MIN_LOSS_MULTIPLIER = 0.5
MAX_LOSS_MULTIPLIER = 1.8

VAR_CONFIDENCE = 0.95

DEFAULT_EXPOSURE = 30_000.0

FUNCTION_EXPOSURES = {
    "Govern": 25_000.0,
    "Identify": 40_000.0,
    "Protect": 100_000.0,
    "Detect": 60_000.0,
    "Respond": 50_000.0,
    "Recover": 35_000.0,
}

REQUIRED_CONTROL_FIELDS = (
    "nist_code",
    "asset_type",
    "function",
)


def validate_simulation_parameters(
    seed: int,
    trials: int,
) -> None:
    """Validate mock-specific simulation parameters."""

    if type(seed) is not int:
        raise TypeError(
            "Simulation seed must be an integer."
        )

    if type(trials) is not int:
        raise TypeError(
            "Simulation trial count must be an integer."
        )

    if trials <= 0:
        raise ValueError(
            "Simulation trial count must be positive."
        )


def get_control_exposures(
    failing_controls: list[dict],
) -> list[float]:
    """Validate controls and resolve synthetic exposures."""

    if not isinstance(failing_controls, list):
        raise TypeError(
            "Failing controls must be provided as a list."
        )

    exposures = []

    for control in failing_controls:

        if not isinstance(control, dict):
            raise TypeError(
                "Each failing control must be a dictionary."
            )

        for field in REQUIRED_CONTROL_FIELDS:

            value = control.get(field)

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ValueError(
                    f"Invalid failing control field: {field}."
                )

        exposure = FUNCTION_EXPOSURES.get(
            control["function"],
            DEFAULT_EXPOSURE,
        )

        exposures.append(exposure)

    return exposures


def run_risk_simulation(
    failing_controls: list[dict],
    seed: int = DEFAULT_SEED,
    trials: int = DEFAULT_TRIALS,
) -> dict[str, float]:
    """Calculate synthetic ALE and VaR in USD.

    Args:
        failing_controls:
            Current failing asset and subcategory pairs.
        seed:
            Mock-specific random generator seed.
        trials:
            Positive number of Monte Carlo trials.

    Returns:
        A dictionary containing annualized_loss_expectancy
        and value_at_risk as finite, non-negative floats.

    Raises:
        TypeError:
            Invalid input structure or simulation parameters.
        ValueError:
            Invalid control fields, trial count, or results.
    """

    validate_simulation_parameters(
        seed=seed,
        trials=trials,
    )

    exposures = get_control_exposures(
        failing_controls
    )

    if not exposures:
        return {
            "annualized_loss_expectancy": 0.0,
            "value_at_risk": 0.0,
        }

    # Local generator preserves global random state.
    rng = random.Random(seed)

    trial_losses = []

    for _ in range(trials):

        total_loss = sum(
            exposure * rng.uniform(
                MIN_LOSS_MULTIPLIER,
                MAX_LOSS_MULTIPLIER,
            )
            for exposure in exposures
        )

        trial_losses.append(total_loss)

    trial_losses.sort()

    annualized_loss_expectancy = float(
        round(mean(trial_losses), 2)
    )

    var_index = min(
        int(trials * VAR_CONFIDENCE),
        trials - 1,
    )

    value_at_risk = float(
        round(trial_losses[var_index], 2)
    )

    results = {
        "annualized_loss_expectancy": (
            annualized_loss_expectancy
        ),
        "value_at_risk": value_at_risk,
    }

    for value in results.values():

        if (
            not math.isfinite(value)
            or value < 0.0
        ):
            raise ValueError(
                "Risk simulation returned invalid metrics."
            )

    return results
