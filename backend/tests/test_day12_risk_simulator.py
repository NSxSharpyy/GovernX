"""Day 12 Monte Carlo risk simulator unit tests."""

import copy
import inspect
import math
import random

from statistics import mean

import pytest

from app.services.mock_risk_simulator import (
    DEFAULT_SEED,
    DEFAULT_TRIALS,
    DEFAULT_EXPOSURE,
    FUNCTION_EXPOSURES,
    get_control_exposures,
    run_risk_simulation,
    validate_simulation_parameters,
)


EXPECTED_KEYS = {
    "annualized_loss_expectancy",
    "value_at_risk",
}

EXPECTED_EXPOSURES = {
    "Govern": 25_000.0,
    "Identify": 40_000.0,
    "Protect": 100_000.0,
    "Detect": 60_000.0,
    "Respond": 50_000.0,
    "Recover": 35_000.0,
}


def make_control(
    function="Protect",
    nist_code="PR.AA-01",
    asset_type="aws_ec2",
):
    """Create a synthetic failing control."""

    return {
        "nist_code": nist_code,
        "asset_type": asset_type,
        "function": function,
    }


# ==========================================================
# Configuration and interface
# ==========================================================


def test_default_configuration():

    assert DEFAULT_SEED == 42
    assert DEFAULT_TRIALS == 1000
    assert DEFAULT_EXPOSURE == 30_000.0


def test_function_exposure_configuration():

    assert FUNCTION_EXPOSURES == EXPECTED_EXPOSURES


def test_production_compatible_interface():

    signature = inspect.signature(
        run_risk_simulation
    )

    required = [
        parameter.name
        for parameter in signature.parameters.values()
        if parameter.default is inspect.Parameter.empty
    ]

    assert required == ["failing_controls"]

    result = run_risk_simulation(
        [make_control()]
    )

    assert set(result) == EXPECTED_KEYS


@pytest.mark.parametrize(
    "function,expected",
    list(EXPECTED_EXPOSURES.items()),
)
def test_function_exposure_mapping(
    function,
    expected,
):

    assert get_control_exposures([
        make_control(function=function)
    ]) == [expected]


def test_unknown_function_exposure():

    assert get_control_exposures([
        make_control(function="Unknown")
    ]) == [30_000.0]


# ==========================================================
# Financial output validation
# ==========================================================


def test_empty_input_returns_zero_metrics():

    assert run_risk_simulation([]) == {
        "annualized_loss_expectancy": 0.0,
        "value_at_risk": 0.0,
    }


@pytest.mark.parametrize(
    "function",
    list(EXPECTED_EXPOSURES),
)
def test_financial_output_bounds(function):

    result = run_risk_simulation([
        make_control(function=function)
    ])

    exposure = EXPECTED_EXPOSURES[function]

    assert set(result) == EXPECTED_KEYS

    for value in result.values():

        assert type(value) is float
        assert math.isfinite(value)
        assert value >= 0.0

        assert (
            exposure * 0.5
            <= value
            <= exposure * 1.8
        )

        assert value == round(value, 2)


def test_unknown_function_financial_bounds():

    result = run_risk_simulation([
        make_control(function="Unknown")
    ])

    for value in result.values():

        assert 15_000.0 <= value <= 54_000.0


def test_mixed_function_financial_bounds():

    controls = [
        make_control(function="Protect"),
        make_control(function="Detect"),
        make_control(function="Govern"),
    ]

    result = run_risk_simulation(controls)

    for value in result.values():

        assert 92_500.0 <= value <= 333_000.0


def test_default_var_exceeds_ale():

    result = run_risk_simulation([
        make_control()
    ])

    assert (
        result["value_at_risk"]
        >= result["annualized_loss_expectancy"]
    )


# ==========================================================
# Independent mathematical verification
# ==========================================================


@pytest.mark.parametrize(
    "seed,trials",
    [
        (42, 1),
        (42, 2),
        (42, 20),
        (42, 100),
        (42, 1000),
        (99, 1000),
    ],
)
def test_independent_simulation_reference(
    seed,
    trials,
):

    controls = [
        make_control(function="Protect"),
        make_control(function="Detect"),
        make_control(function="Govern"),
    ]

    # Independent reference calculation.
    rng = random.Random(seed)

    reference_losses = []

    for _ in range(trials):

        protect_loss = (
            100_000.0 * rng.uniform(0.5, 1.8)
        )

        detect_loss = (
            60_000.0 * rng.uniform(0.5, 1.8)
        )

        govern_loss = (
            25_000.0 * rng.uniform(0.5, 1.8)
        )

        reference_losses.append(
            protect_loss
            + detect_loss
            + govern_loss
        )

    expected_ale = round(
        mean(reference_losses),
        2,
    )

    ordered = sorted(reference_losses)

    expected_var = round(
        ordered[int(trials * 0.95)],
        2,
    )

    result = run_risk_simulation(
        controls,
        seed=seed,
        trials=trials,
    )

    assert result == {
        "annualized_loss_expectancy": expected_ale,
        "value_at_risk": expected_var,
    }


def test_recorded_default_simulation():

    controls = [
        make_control(function="Protect"),
        make_control(function="Detect"),
        make_control(function="Govern"),
    ]

    assert run_risk_simulation(controls) == {
        "annualized_loss_expectancy": 214932.95,
        "value_at_risk": 284142.60,
    }


def test_single_trial_metrics_are_equal():

    result = run_risk_simulation(
        [make_control()],
        trials=1,
    )

    assert (
        result["annualized_loss_expectancy"]
        == result["value_at_risk"]
    )


# ==========================================================
# Determinism and state isolation
# ==========================================================


def test_default_seed_is_deterministic():

    controls = [make_control()]

    assert (
        run_risk_simulation(controls)
        == run_risk_simulation(controls)
    )


def test_explicit_seed_is_deterministic():

    controls = [make_control()]

    assert (
        run_risk_simulation(controls, seed=99)
        == run_risk_simulation(controls, seed=99)
    )


def test_different_seeds_change_results():

    controls = [make_control()]

    assert (
        run_risk_simulation(controls, seed=42)
        != run_risk_simulation(controls, seed=99)
    )


def test_global_random_state_is_preserved():

    before = random.getstate()

    run_risk_simulation(
        [make_control()]
    )

    assert random.getstate() == before


def test_input_data_is_not_modified():

    controls = [
        make_control(function="Protect"),
        make_control(function="Detect"),
    ]

    original = copy.deepcopy(controls)

    run_risk_simulation(controls)

    assert controls == original


def test_results_are_independent_objects():

    controls = [make_control()]

    first = run_risk_simulation(controls)
    second = run_risk_simulation(controls)

    assert first == second
    assert first is not second

    first["value_at_risk"] = -1.0

    assert second["value_at_risk"] >= 0.0


# ==========================================================
# Duplicate and inventory handling
# ==========================================================


def test_duplicate_controls_are_preserved():

    control = make_control()

    exposures = get_control_exposures([
        control.copy(),
        control.copy(),
        control.copy(),
    ])

    assert exposures == [
        100_000.0,
        100_000.0,
        100_000.0,
    ]


def test_additional_controls_increase_exposure():

    control = make_control()

    single = run_risk_simulation([
        control.copy()
    ])

    multiple = run_risk_simulation([
        control.copy()
        for _ in range(5)
    ])

    for key in EXPECTED_KEYS:

        assert multiple[key] > single[key]


def test_asset_type_does_not_change_mock_exposure():

    ec2 = run_risk_simulation([
        make_control(asset_type="aws_ec2")
    ])

    endpoint = run_risk_simulation([
        make_control(asset_type="endpoint")
    ])

    assert ec2 == endpoint


def test_large_control_inventory():

    controls = [
        make_control()
        for _ in range(1000)
    ]

    result = run_risk_simulation(
        controls,
        trials=1000,
    )

    for value in result.values():

        assert math.isfinite(value)

        assert (
            50_000_000.0
            <= value
            <= 180_000_000.0
        )


# ==========================================================
# Invalid simulation parameters
# ==========================================================


@pytest.mark.parametrize(
    "seed",
    [None, True, False, 1.5, "42", [], {}],
)
def test_invalid_seed_type(seed):

    with pytest.raises(TypeError):

        run_risk_simulation(
            [make_control()],
            seed=seed,
        )


@pytest.mark.parametrize(
    "seed",
    [0, -42, 42, 999999],
)
def test_valid_integer_seeds(seed):

    validate_simulation_parameters(
        seed=seed,
        trials=1000,
    )


@pytest.mark.parametrize(
    "trials",
    [None, True, False, 1.5, "1000", [], {}],
)
def test_invalid_trial_type(trials):

    with pytest.raises(TypeError):

        run_risk_simulation(
            [make_control()],
            trials=trials,
        )


@pytest.mark.parametrize(
    "trials",
    [0, -1, -1000],
)
def test_nonpositive_trial_count(trials):

    with pytest.raises(ValueError):

        run_risk_simulation(
            [make_control()],
            trials=trials,
        )


def test_empty_input_still_validates_parameters():

    with pytest.raises(ValueError):

        run_risk_simulation(
            [],
            trials=0,
        )


# ==========================================================
# Invalid control inputs
# ==========================================================


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        {},
        "invalid",
        123,
        True,
        (),
        set(),
    ],
)
def test_invalid_control_collection(invalid):

    with pytest.raises(TypeError):

        run_risk_simulation(invalid)


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        123,
        "invalid",
        [],
        True,
    ],
)
def test_invalid_control_record(invalid):

    with pytest.raises(TypeError):

        run_risk_simulation([invalid])


@pytest.mark.parametrize(
    "field",
    ["nist_code", "asset_type", "function"],
)
def test_missing_required_control_field(field):

    control = make_control()

    del control[field]

    with pytest.raises(ValueError):

        run_risk_simulation([control])


@pytest.mark.parametrize(
    "field",
    ["nist_code", "asset_type", "function"],
)
@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "",
        " ",
        "\t\n",
        123,
        True,
        [],
        {},
    ],
)
def test_invalid_control_field_value(
    field,
    invalid,
):

    control = make_control()

    control[field] = invalid

    with pytest.raises(ValueError):

        run_risk_simulation([control])


def test_mixed_valid_and_invalid_controls():

    controls = [
        make_control(),
        {},
    ]

    with pytest.raises(ValueError):

        run_risk_simulation(controls)


def test_extra_fields_do_not_change_results():

    original = make_control()

    extended = {
        **original,
        "asset_id": 123,
        "details": "Synthetic metadata",
    }

    assert (
        run_risk_simulation([original])
        == run_risk_simulation([extended])
    )
