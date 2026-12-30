# GovernX — Gap Analysis API Contract

## 1. Overview

Day 11 introduces a read-only API for calculating
current maturity gaps across all six NIST CSF 2.0
functions.

The endpoint combines seeded target maturity profiles
with the latest compliance observations.

## 2. Endpoint

- Method: GET
- Path: /api/v1/gaps
- Success status: 200 OK
- Request body: None
- Query parameters: None
- Response model: list[GapEntry]
- Database writes: None

## 3. Supported functions

1. Govern
2. Identify
3. Protect
4. Detect
5. Respond
6. Recover

All six functions are returned, including functions
without assessment data.

## 4. Response schema

| Field | Type | Constraints |
|---|---|---|
| function | string | One of six supported functions |
| current_tier | float or null | 0.0 to 4.0 |
| target_tier | float or null | 1.0 to 4.0 |
| gap | float or null | -3.0 to 4.0 |
| checks_considered | integer | Non-negative |

All fields are required, including nullable fields.
Unexpected response fields are prohibited.

## 5. Calculation rules

### Target maturity

Target maturity is the arithmetic mean of target tiers
across all seeded subcategories belonging to a function.

Each subcategory contributes exactly once, regardless
of how many assets have been assessed.

Individual target tiers must be integers from 1 to 4.

### Current maturity

Current maturity is calculated using the existing
Day 8 temporary maturity scorer.

Only the latest observation for each asset and
subcategory pair is considered.

Latest observations are selected by:

1. checked_at descending
2. RawCheck ID descending

Only pass and fail observations contribute to scoring.

Not-applicable and error observations are excluded.
A latest excluded observation does not cause fallback
to an older scoreable observation.

### Gap calculation

gap = round(target_tier - current_tier, 2)

Positive gaps indicate maturity below target.
Zero indicates target alignment.
Negative gaps indicate maturity above target.

### Missing assessment data

When no scoreable checks exist:

- current_tier is null.
- gap is null.
- checks_considered is zero.
- target_tier remains available if a profile exists.

When no target profile exists, all maturity and gap
fields are null.

Unassessed functions must not be represented as failed
functions.

## 6. Sorting

Assessed functions are sorted by descending gap.

Equal gaps use the canonical function order:

Govern, Identify, Protect, Detect, Respond, Recover.

Unassessed functions appear last in canonical order.

## 7. Example response

The following example represents a complete response
after an initial compliance scan.

```json
[
  {
    "function": "Protect",
    "current_tier": 0.0,
    "target_tier": 4.0,
    "gap": 4.0,
    "checks_considered": 1
  },
  {
    "function": "Respond",
    "current_tier": 1.71,
    "target_tier": 3.5,
    "gap": 1.79,
    "checks_considered": 2
  },
  {
    "function": "Govern",
    "current_tier": 1.5,
    "target_tier": 3.0,
    "gap": 1.5,
    "checks_considered": 2
  },
  {
    "function": "Detect",
    "current_tier": 3.0,
    "target_tier": 3.0,
    "gap": 0.0,
    "checks_considered": 1
  },
  {
    "function": "Identify",
    "current_tier": null,
    "target_tier": 3.0,
    "gap": null,
    "checks_considered": 0
  },
  {
    "function": "Recover",
    "current_tier": null,
    "target_tier": 3.0,
    "gap": null,
    "checks_considered": 0
  }
]
