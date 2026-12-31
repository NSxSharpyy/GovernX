# GovernX Risk Simulation Integration Contract

## 1. Purpose

Day 12 introduces financial risk simulation into the
existing GovernX ingestion pipeline.

The backend invokes a temporary Monte Carlo simulator
when configuration drift introduces newly failed controls.

The temporary implementation will eventually be replaced
by the production financial risk engine delivered by Member 4.

## 2. Implementation Status

The Day 12 simulator is a development mock.

Its financial estimates are synthetic and must not be
interpreted as validated financial exposure, actuarial
estimates, or authoritative business risk assessments.

## 3. Simulation Interface

The production-compatible interface is:

    run_risk_simulation(failing_controls: list[dict]) -> dict

The temporary mock additionally supports optional seed
and trial-count parameters for reproducible testing.

Default mock configuration:

- Random seed: 42
- Simulation trials: 1000
- Currency: USD
- Value at Risk confidence level: nominal 95 percent

The production integration must require only the
failing_controls argument.

## 4. Input Contract

Each failing control is represented by a dictionary
containing the following fields:

| Field | Type | Description |
|-------|------|-------------|
| nist_code | string | NIST CSF subcategory code |
| asset_type | string | GovernX asset type value |
| function | string | NIST CSF function |

Example input:

    [
        {
            "nist_code": "PR.AA-01",
            "asset_type": "aws_ec2",
            "function": "Protect"
        },
        {
            "nist_code": "DE.CM-01",
            "asset_type": "endpoint",
            "function": "Detect"
        }
    ]

Each input entry represents one currently failing
asset and subcategory pair.

Identical dictionaries may legitimately represent
different affected assets and must not be deduplicated
solely by their dictionary contents.

An empty input list returns zero-valued financial metrics.

## 5. Current Compliance State

The risk orchestrator must evaluate the latest available
check for every asset and NIST subcategory.

Latest checks are determined using:

1. checked_at descending.
2. RawCheck ID descending as the tie-breaker.

The existing shared query utilities must be reused.

Only checks whose latest status is fail are included.

Historical failures superseded by pass, error, or
not_applicable results must not be included.

The input represents the current observed system-wide
compliance state, not only the newly ingested scan.

Input ordering must be deterministic for reproducible
simulation results.

## 6. Trigger Conditions

The simulator is invoked only when the existing Day 10
drift detector returns at least one newly_failed event.

A newly_failed event represents a transition from
pass to fail between the current scan and its immediate
predecessor.

The simulator is invoked once per qualifying ingestion,
regardless of the number of newly_failed events.

The following do not independently trigger simulation:

- Initial scans.
- Unchanged compliance status.
- Improved controls.
- Newly observed controls without matching previous checks.
- Other drift transitions.

Existing drift classification must remain unchanged.

## 7. Mock Financial Exposure Model

The temporary simulator assigns synthetic exposure
values according to the NIST CSF function.

| NIST function | Base exposure in USD |
|---------------|----------------------|
| Govern | 25000 |
| Identify | 40000 |
| Protect | 100000 |
| Detect | 60000 |
| Respond | 50000 |
| Recover | 35000 |
| Unknown function fallback | 30000 |

For each trial, every failing control receives an
independent uniformly distributed multiplier between
0.5 and 1.8.

The resulting control losses are summed to obtain the
simulated total loss for that trial.

The mock uses a local random number generator to avoid
modifying global random state.

The trial count must be a positive integer.

## 8. Output Contract

The simulation returns a dictionary containing:

| Field | Type | Unit |
|-------|------|------|
| annualized_loss_expectancy | float | USD |
| value_at_risk | float | USD |

Annualized Loss Expectancy (ALE) is represented by the
arithmetic mean of simulated trial losses.

Value at Risk (VaR) is represented by the mock's
95-percent order statistic of simulated trial losses.

The mock sorts trial losses in ascending order and
selects the zero-based index int(trials * 0.95).

Both outputs are rounded to two decimal places.

Outputs must be finite and non-negative.

The backend must reject invalid simulation results
before committing the ingestion transaction.

## 9. Ingestion Response Contract

POST /api/v1/ingest retains its existing response fields
and adds:

| Field | Type | Default |
|-------|------|---------|
| risk_recalculated | boolean | false |
| annualized_loss_expectancy | float or null | null |
| value_at_risk | float or null | null |

When simulation is triggered successfully:

- risk_recalculated is true.
- Both financial metrics contain validated values.

When simulation is not triggered:

- risk_recalculated is false.
- Both financial metrics are null.

Null represents a financial metric that was not
recalculated for this scan, rather than zero risk.

The existing HTTP 201 success status remains unchanged.

## 10. Database Persistence

The existing RiskMetric model is reused.

Financial metrics are stored in:

- RiskMetric.annualized_loss_expectancy
- RiskMetric.value_at_risk

The values are associated with the newly ingested scan.

The existing overall_maturity_tier value is preserved.

Only one RiskMetric record is permitted per scan.

No additional database migration is required.

## 11. Transaction Safety

The ingestion transaction must follow this sequence:

1. Validate the scanner payload.
2. Create the scan history record.
3. Persist raw compliance checks.
4. Calculate the maturity tier.
5. Create the RiskMetric record.
6. Flush pending database changes.
7. Evaluate configuration drift.
8. Load current failing controls when triggered.
9. Invoke the risk simulator.
10. Validate and persist financial metrics.
11. Validate the ingestion response.
12. Commit the transaction.

The risk orchestrator must not independently commit
or roll back the database session.

The ingestion endpoint owns the transaction.

Any simulation, validation, persistence, or database
failure must prevent partial ingestion.

Internal failures must produce sanitized error responses
without exposing database credentials or sensitive data.

## 12. Historical Financial Metrics

Existing financial metrics remain associated with their
original scans.

Scans that do not trigger simulation retain null
financial metrics.

Previously calculated financial values must not be
silently copied into subsequent scan records.

The existing history API continues to expose persisted
financial metrics using its established field names.

## 13. Known Limitations

The mock financial model uses synthetic exposure values.

It does not incorporate validated asset valuations,
incident frequencies, insurance coverage, business
impact analysis, or calibrated loss distributions.

Asset type is included in the integration contract
but does not independently affect mock exposure values.

The calculated ALE and VaR are development estimates.

The drift detector compares the current scan against
its immediate global predecessor. Consequently, sparse
or interleaved scanner submissions may not trigger
simulation for every newly observed failure.

Improved controls do not independently trigger a new
simulation. Therefore, the most recent calculated
financial estimate may become stale.

The current compliance state reflects the latest
observed checks, not necessarily real-time asset state.

Concurrent ingestion consistency requires separate
validation before production deployment.

## 14. Production Engine Replacement

The production financial risk engine must preserve
the documented input and output contract.

Replacing the mock should not require changes to:

- Scanner ingestion payloads.
- Database schema.
- Ingestion response field names.
- Existing history response field names.
- Drift classification rules.

Production deployment requires independent validation
of the financial model, concurrency behaviour, and
performance characteristics.
