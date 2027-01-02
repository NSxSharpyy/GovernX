# Days 14–15 — CRITICAL MILESTONE: Mid-Project Audit

## Objective

Demonstrate that incoming AWS configuration drift is immediately
persisted and propagated throughout the GovernX backend.

## Audit scenario

An AWS IAM user initially passes the MFA compliance control
`PR.AA-01`. A subsequent scan reports that MFA has been removed.

The audit uses real HTTP requests against the running FastAPI service,
rather than calling internal application functions.

## Live verification results

**Overall result: PASS**

All seven live audit steps passed.

| Step | Verification | Result |
|---|---|---|
| 1 | Ingest passing baseline AWS scan | PASS |
| 2 | Capture baseline Protect maturity | PASS |
| 3 | Ingest drifted MFA scan and trigger risk recalculation | PASS |
| 4 | Confirm immediate Protect pass-rate drop | PASS |
| 5 | Confirm newly failed control through drift API | PASS |
| 6 | Confirm findings reflect current failure | PASS |
| 7 | Confirm Protect gap increased | PASS |

## Measured results

### Baseline

- Scan ID: 3
- Protect pass rate: 100%
- Maturity tier: 4.0
- Risk recalculation: Not triggered

### After AWS configuration drift

- Scan ID: 4
- Protect pass rate: 0%
- Maturity tier: 0.0
- Newly failed controls: 1
- Drift type: `newly_failed`
- Previous status: `pass`
- Current status: `fail`
- Protect gap: 4.0

### Financial risk orchestration

The drifted scan automatically triggered risk recalculation.

- Annualized Loss Expectancy (ALE): 116633.06
- Value at Risk (VaR): 174562.47
- Risk recalculated: true

Both financial risk values are positive.

## Implementation files

- `scripts/mid_project_audit.py`
- `tests/test_day14_15_mid_project_audit.py`
- `docs/days14-15-milestone.md`
- `logs/mid_project_audit_report.json`

## Regression testing

Full backend test suite:

- Passed: 1,107
- Skipped: 10
- Failed: 0
- Warnings: 1 Starlette/httpx deprecation warning
- Execution time: 56.51 seconds

## Week 2 cumulative capabilities

- Day 8: Automatic maturity scoring.
- Day 9: Historical time-series.
- Day 10: Drift detection.
- Day 11: Gap analysis.
- Day 12: Financial risk orchestration.
- Day 13: Performance and cache optimization.
- Days 14–15: Integrated live Mapping Audit.

## Known integration dependencies

The production AWS scanner, production maturity scorer, and
production Monte Carlo engine remain separate integration
dependencies where applicable.

## Final result

**MID-PROJECT MILESTONE: PASS**

The live audit demonstrated that an AWS MFA configuration drift
event propagates through ingestion, maturity scoring, drift
detection, risk orchestration, findings, and gap analysis.

The full backend regression suite also passed.

## Sign-off

- Result: PASS
- Approved by: __________________
- Date: __________________
