# GovernX NIST CSF 2.0 Matrix Data Contract

## 1. Purpose

This document defines the JSON data contract between the GovernX
NIST compliance scoring engine and the backend database seeding
component.

The contract ensures consistent, validated, and reproducible
import of NIST CSF 2.0 subcategory records.

## 2. Ownership

- Data provider: Member 2 - NIST Compliance Scoring Engine
- Data consumer: Member 3 - Backend and API Integration
- Framework: NIST Cybersecurity Framework 2.0
- Contract version: 1.1 (proposed hardened contract)
- Previous contract version: 1.0
- Provider confirmation: Pending
- Default file: `data/nist_matrix.json`
- Destination table: `nist_subcategories`

## 3. JSON Structure

The input file must contain a non-empty JSON array of objects.

Each object must represent exactly one NIST CSF 2.0
subcategory.

Example:

```json
[
  {
    "code": "GV.OC-01",
    "function": "Govern",
    "category": "Organizational Context",
    "description": "The organizational mission is understood and informs cybersecurity risk management.",
    "target_tier": 3
  }
]
```

The example illustrates the expected structure. It is not a
complete or authoritative NIST compliance matrix.

## 4. Required Fields

| Field | Type | Required | Constraints |
| --- | --- | --- | --- |
| code | string | Yes | Unique, non-empty, maximum 20 characters |
| function | string | Yes | One of the six supported functions |
| category | string | Yes | Non-empty, maximum 100 characters |
| description | string | Yes | Non-empty, maximum 4096 characters |
| target_tier | integer | Yes | Integer between 1 and 4 |

Unknown or additional fields are not permitted.

Null values are not permitted for required fields.

## 5. Supported NIST CSF 2.0 Functions

| Prefix | Function |
| --- | --- |
| GV | Govern |
| ID | Identify |
| PR | Protect |
| DE | Detect |
| RS | Respond |
| RC | Recover |

Function names are case-sensitive.

The function name must agree with the prefix of the
subcategory code.

## 6. Subcategory Code Format

Subcategory codes must follow the expected CSF 2.0 identifier
structure.

Examples:

- GV.OC-01
- ID.AM-01
- PR.AA-01
- DE.CM-01
- RS.MI-01
- RC.RP-01

Expected structural pattern:

```text
^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-[0-9]{2}$
```

Structural validation does not independently establish that
a code exists in the official NIST CSF 2.0 catalog.

The data provider is responsible for supplying accurate
framework identifiers, categories, and descriptions.

Duplicate subcategory codes within a single input file
are prohibited.

## 7. Target Tier

The target_tier field must contain an integer from 1 to 4.

| Value | Tier label |
| --- | --- |
| 1 | Partial |
| 2 | Risk Informed |
| 3 | Repeatable |
| 4 | Adaptive |

The field is a GovernX-specific scoring target.

NIST CSF 2.0 Implementation Tiers characterize organizational
cybersecurity risk governance and management practices.
They are not officially assigned to individual subcategories.

GovernX uses this field as an application-specific target
for its internal scoring model.

Boolean values, floating-point numbers, and numeric strings
must not be accepted as integer tier values.

## 8. Validation Rules

The backend must reject:

1. Missing or unreadable input files.
2. Invalid JSON syntax.
3. A top-level value that is not an array.
4. Empty arrays.
5. Array entries that are not objects.
6. Missing required fields.
7. Unknown or additional fields.
8. Invalid field types.
9. Empty or whitespace-only strings.
10. Invalid subcategory code formats.
11. Unsupported function names.
12. Function and code prefix mismatches.
13. Duplicate subcategory codes.
14. Target tiers outside the permitted range.
15. Values exceeding database column length limits.
16. Files exceeding 5 MiB (5,242,880 bytes).
17. Files containing invalid UTF-8 encoding.
18. Duplicate JSON object keys.
19. Non-standard JSON numeric constants.
20. Unpaired Unicode surrogate characters.
21. Embedded null characters in text fields.
22. Descriptions exceeding 4096 characters.
23. Excessive JSON nesting that prevents parsing.
24. Unsupported numeric values that prevent parsing.

The complete input must be validated before a database
session is opened.

### Resource and text safety

The loader reads at most 5 MiB plus one byte to detect
oversized input before JSON parsing.

All text fields must support strict UTF-8 encoding.
Valid international Unicode text is supported.

The file size limit restricts input bytes, not total
runtime memory consumption.

The description limit is measured in Python Unicode
characters rather than encoded bytes.

These restrictions are GovernX application-level
safeguards, not official NIST requirements.

The loader assumes a trusted local file location.
Concurrent malicious file replacement and concurrent
seeding are outside the current implementation scope.

## 9. Database Mapping

| JSON Field | Database Column |
| --- | --- |
| code | nist_subcategories.code |
| function | nist_subcategories.function |
| category | nist_subcategories.category |
| description | nist_subcategories.description |
| target_tier | nist_subcategories.target_tier |

The database-generated id field must not be supplied
in the input JSON.

The code column is the unique identifier used for
insert and update operations.

## 10. Seeding Behavior

The database seeder must:

- Validate the complete input before writing records.
- Insert records whose codes do not exist.
- Update records whose codes already exist.
- Preserve existing database identifiers.
- Prevent duplicate records.
- Commit the operation as a single transaction.
- Roll back the transaction if a database error occurs.
- Close the database session after processing.
- Report inserted, updated, and total processed records.

Repeated execution with the same valid input must not
increase the number of database records.

Existing records absent from the input file must not
be automatically deleted.

The updated count represents existing records processed,
including records whose values remain unchanged.

## 11. Error Handling

Validation failures must prevent database writes.

Database failures during the seeding transaction must
trigger rollback.

Automated tests verify rollback of both flushed insertions
and updates using an isolated SQLite database and a
simulated commit failure.

File inspection, file reading, decoding and JSON parsing
errors are converted into controlled validation failures.

Error messages should identify the invalid record or
field without exposing database credentials or other
sensitive configuration values.

## 12. Development Mock Data

Until the final matrix is provided by Member 2,
the backend will use a temporary development dataset.

The mock dataset will contain:

- 12 subcategory records.
- Two records for each supported function.
- Unique subcategory codes.
- Valid target tier values.
- Illustrative compliance descriptions.

The mock dataset is intended for development, integration,
and automated testing.

Official framework reference:

- NIST CSWP 29, The NIST Cybersecurity Framework (CSF) 2.0.
- Published February 26, 2024.
- https://doi.org/10.6028/NIST.CSWP.29
- Appendix A: CSF Core.

The descriptions are illustrative summaries rather than
authoritative reproductions of the complete CSF outcomes.

It must not be represented as a complete NIST CSF 2.0
compliance catalog or used as authoritative compliance
assessment data.

## 13. Acceptance Criteria

The implementation is considered successful when:

- Valid JSON records are imported successfully.
- All six NIST functions are represented in the mock data.
- Invalid input is rejected before database writes.
- Duplicate input codes are rejected.
- Existing records can be updated without duplication.
- Repeated seeding preserves the database record count.
- Database failures do not leave partially seeded records.
- Automated tests use isolated databases.
- Existing regression tests continue to pass.
- File size and description length boundaries are tested.
- Unsafe Unicode and null characters are rejected.
- File access and parsing failures are handled safely.
- Mixed insertion and update rollback is verified.

## 14. Integration Handoff

Member 2 must provide the final NIST CSF 2.0 matrix using
this contract.

The final dataset must be reviewed for framework accuracy
before replacing the temporary development dataset.

Any incompatible changes to this contract must be
coordinated between the data provider and backend
integration owner.

Member 2 must confirm compatibility with the proposed
version 1.1 resource and text restrictions before the
final dataset is integrated.
