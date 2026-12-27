# GovernX - Maturity Scoring Contract

## 1. Purpose

The maturity scoring interface connects the GovernX telemetry
ingestion pipeline to Member 2's NIST maturity scoring engine.

Every successfully ingested scan must automatically calculate
and persist an overall maturity score.

## 2. Implementation Status

Current implementation: MOCK / TEMPORARY

Module:
app/services/mock_maturity_scorer.py

The mock scorer enables independent backend development until
Member 2 delivers the production scoring implementation.

The mock score is a development heuristic and must not be
represented as an authoritative NIST CSF maturity assessment.

## 3. Function Signature

    def compute_maturity_tier(
        check_results: list[dict]
    ) -> float:

The scoring function must be synchronous and deterministic.

It must not perform database commits, external network
requests, or modify the supplied input.

## 4. Input Contract

The function receives a list of dictionaries containing
validated compliance check results for a single scan.

Example:

    [
        {"status": "pass", "target_tier": 3},
        {"status": "fail", "target_tier": 4},
        {"status": "not_applicable", "target_tier": 2},
        {"status": "error", "target_tier": 3}
    ]

Required fields:

| Field | Type | Allowed Values |
|-------|------|----------------|
| status | string | pass, fail, not_applicable, error |
| target_tier | integer | 1, 2, 3, 4 |

The backend obtains target_tier from the corresponding
NISTSubcategory database record.

The scorer must not trust target tiers supplied directly
by external scanner clients.

## 5. Output Contract

The function returns a finite float between 0.0 and 4.0,
inclusive.

Example:

    2.4

The result represents the overall calculated maturity score
for the current scan.

NaN, infinity, negative values and values above 4.0
are invalid.

## 6. Temporary Scoring Algorithm

The mock scorer considers only pass and fail results.

Results marked not_applicable or error are excluded.

Calculation:

    achieved_sum = sum of target tiers for passing checks

    target_sum = sum of target tiers for scoreable checks

    ratio = achieved_sum / target_sum

    maturity_tier = ratio * maximum scoreable target tier

The final result is rounded to two decimal places and
bounded between 0.0 and 4.0.

If no scoreable checks exist, the mock scorer returns 0.0.

## 7. Expected Mock Scoring Examples

| Input Scenario | Expected Score |
|----------------|----------------|
| All pass, target tier 3 | 3.0 |
| All fail | 0.0 |
| One pass and one fail, both tier 4 | 2.0 |
| Passing tier 4 and excluded N/A check | 4.0 |
| Empty input | 0.0 |
| Only N/A and error checks | 0.0 |

## 8. Ingestion Integration

Endpoint:

    POST /api/v1/ingest

Processing sequence:

1. Validate incoming scanner telemetry.
2. Resolve NIST subcategories.
3. Create ScanHistory.
4. Resolve or create Assets.
5. Create RawCheck records.
6. Build validated scoring input.
7. Execute compute_maturity_tier().
8. Validate the returned maturity score.
9. Create one RiskMetric record for the scan.
10. Validate the API response.
11. Commit the complete database transaction.
12. Return HTTP 201 Created.

## 9. Database Persistence

Table:

    risk_metrics

Required fields for Day 8:

- scan_id
- overall_maturity_tier

Financial risk fields remain nullable until the
financial risk engine is integrated.

Each successfully scored scan must have exactly one
associated RiskMetric record.

## 10. Transaction and Failure Handling

Ingestion and scoring must execute within the same
database transaction.

If scoring, score validation, database persistence,
or response validation fails, the entire transaction
must be rolled back.

No incomplete scan or orphaned risk metric should remain.

Internal exception details must not be exposed to clients.

## 11. API Response

Example successful response:

    {
        "scan_id": 1,
        "raw_check_count": 3,
        "status": "ingested",
        "maturity_tier": 2.4
    }

The existing response fields must remain available.

## 12. Member 2 Replacement Plan

Member 2 will deliver:

    app/services/maturity_scorer.py

The production scorer must implement the same public
function name, input contract and output contract.

Current import:

    from app.services.mock_maturity_scorer import compute_maturity_tier

Future import:

    from app.services.maturity_scorer import compute_maturity_tier

If the production implementation satisfies this contract,
the ingestion endpoint should require only an import change.

The complete regression test suite must pass before the
production scorer replaces the temporary implementation.

## 13. Ownership

Backend and API Integration:
- Define and maintain the integration contract.
- Invoke the scoring function.
- Validate scoring output.
- Persist RiskMetric records.
- Maintain transaction integrity.

Member 2 - Maturity Scoring Engine:
- Implement the production scoring algorithm.
- Maintain compatibility with the agreed interface.
- Validate the methodology and scoring correctness.
