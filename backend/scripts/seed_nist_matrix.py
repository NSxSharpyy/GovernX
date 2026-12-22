"""GovernX NIST CSF 2.0 matrix validation and database seeding."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal
from app.models.models import NISTSubcategory

# ==========================================================
# Configuration
# ==========================================================

DEFAULT_MATRIX_PATH = (
    Path(__file__).resolve().parents[1]
    / "data"
    / "nist_matrix.json"
)

# Application-level resource limits for matrix imports.
MAX_MATRIX_BYTES = 5 * 1024 * 1024
MAX_DESCRIPTION_LENGTH = 4096

REQUIRED_FIELDS = frozenset(
    {
        "code",
        "function",
        "category",
        "description",
        "target_tier",
    }
)

VALID_FUNCTIONS = {
    "GV": "Govern",
    "ID": "Identify",
    "PR": "Protect",
    "DE": "Detect",
    "RS": "Respond",
    "RC": "Recover",
}

CODE_PATTERN = re.compile(
    r"^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-[0-9]{2}$"
)

STRING_LENGTH_LIMITS = {
    "code": 20,
    "function": 50,
    "category": 100,
}


# ==========================================================
# Exceptions
# ==========================================================


class MatrixValidationError(ValueError):
    """Raised when the NIST matrix violates the data contract."""


# ==========================================================
# JSON parsing helpers
# ==========================================================


def _reject_duplicate_keys(
    pairs: list[tuple[str, Any]],
) -> dict[str, Any]:
    """Reject duplicate keys within a JSON object."""

    result = {}

    for key, value in pairs:
        if key in result:
            raise MatrixValidationError(
                "Duplicate JSON object key detected."
            )

        result[key] = value

    return result


def _reject_nonstandard_constant(value: str) -> None:
    """Reject non-standard JSON constants such as NaN."""

    raise MatrixValidationError(
        "Non-standard JSON numeric constant detected."
    )


# ==========================================================
# Individual record validation
# ==========================================================


def _validate_record(
    record: Any,
    index: int,
    seen_codes: set[str],
) -> dict[str, Any]:
    """Validate one NIST matrix record."""

    prefix = f"Record {index}"

    if not isinstance(record, dict):
        raise MatrixValidationError(
            f"{prefix}: expected a JSON object."
        )

    actual_fields = set(record)

    missing_fields = REQUIRED_FIELDS - actual_fields
    extra_fields = actual_fields - REQUIRED_FIELDS

    if missing_fields:
        fields = ", ".join(sorted(missing_fields))

        raise MatrixValidationError(
            f"{prefix}: missing required fields: {fields}."
        )

    if extra_fields:
        raise MatrixValidationError(
            f"{prefix}: unexpected fields detected."
        )

    string_fields = (
        "code",
        "function",
        "category",
        "description",
    )

    for field in string_fields:
        value = record[field]

        if not isinstance(value, str):
            raise MatrixValidationError(
                f"{prefix}: {field} must be a string."
            )

        if not value.strip():
            raise MatrixValidationError(
                f"{prefix}: {field} cannot be empty."
            )

        limit = STRING_LENGTH_LIMITS.get(field)

        if limit is not None and len(value) > limit:
            raise MatrixValidationError(
                f"{prefix}: {field} exceeds "
                f"the maximum length of {limit} characters."
            )

    code = record["code"]
    function = record["function"]
    target_tier = record["target_tier"]

    if CODE_PATTERN.fullmatch(code) is None:
        raise MatrixValidationError(
            f"{prefix}: invalid subcategory code format."
        )

    if function not in VALID_FUNCTIONS.values():
        raise MatrixValidationError(
            f"{prefix}: unsupported NIST function."
        )

    code_prefix = code.split(".", maxsplit=1)[0]
    expected_function = VALID_FUNCTIONS[code_prefix]

    if function != expected_function:
        raise MatrixValidationError(
            f"{prefix}: function does not match "
            "the subcategory code prefix."
        )

    if code in seen_codes:
        raise MatrixValidationError(
            f"{prefix}: duplicate subcategory code: {code}."
        )

    if type(target_tier) is not int:
        raise MatrixValidationError(
            f"{prefix}: target_tier must be an integer."
        )

    if not 1 <= target_tier <= 4:
        raise MatrixValidationError(
            f"{prefix}: target_tier must be between 1 and 4."
        )

    seen_codes.add(code)

    return {
        "code": code,
        "function": function,
        "category": record["category"],
        "description": record["description"],
        "target_tier": target_tier,
    }


# ==========================================================
# Complete matrix validation
# ==========================================================


def _validate_text_safety(
    records: list[dict[str, Any]],
) -> None:
    """Reject unsupported text before database access."""

    for index, record in enumerate(records, start=1):
        for field in ("code", "function", "category", "description"):
            value = record[field]

            try:
                value.encode("utf-8", errors="strict")
            except UnicodeEncodeError:
                raise MatrixValidationError(
                    f"Record {index}: {field} contains invalid Unicode."
                ) from None

            if "\x00" in value:
                raise MatrixValidationError(
                    f"Record {index}: {field} contains a null character."
                )

        if len(record["description"]) > MAX_DESCRIPTION_LENGTH:
            raise MatrixValidationError(
                f"Record {index}: description exceeds "
                f"{MAX_DESCRIPTION_LENGTH} characters."
            )


def _validate_matrix_structure(
    records: Any,
) -> list[dict[str, Any]]:
    """Validate the complete NIST matrix before database writes."""

    if not isinstance(records, list):
        raise MatrixValidationError(
            "Matrix must be a JSON array."
        )

    if not records:
        raise MatrixValidationError(
            "Matrix must contain at least one record."
        )

    validated_records = []
    seen_codes: set[str] = set()

    for index, record in enumerate(records, start=1):
        validated_record = _validate_record(
            record=record,
            index=index,
            seen_codes=seen_codes,
        )

        validated_records.append(validated_record)

    return validated_records


# ==========================================================
# Matrix file loading
# ==========================================================


def validate_matrix(records: Any) -> list[dict[str, Any]]:
    """Validate matrix structure and text safety."""

    validated = _validate_matrix_structure(records)
    _validate_text_safety(validated)

    return validated


def load_matrix(
    file_path: str | Path = DEFAULT_MATRIX_PATH,
) -> list[dict[str, Any]]:
    """Load a bounded UTF-8 JSON file and validate its contents."""

    path = Path(file_path)

    try:
        if not path.is_file():
            raise MatrixValidationError(
                "Matrix file does not exist or is not a regular file."
            )

        with path.open("rb") as file:
            raw_data = file.read(MAX_MATRIX_BYTES + 1)

        if len(raw_data) > MAX_MATRIX_BYTES:
            raise MatrixValidationError(
                f"Matrix file exceeds {MAX_MATRIX_BYTES} bytes."
            )

        content = raw_data.decode("utf-8", errors="strict")

        records = json.loads(
            content,
            object_pairs_hook=_reject_duplicate_keys,
            parse_constant=_reject_nonstandard_constant,
        )

    except MatrixValidationError:
        raise

    except json.JSONDecodeError as exc:
        raise MatrixValidationError(
            f"Invalid JSON at line {exc.lineno}, "
            f"column {exc.colno}."
        ) from None

    except UnicodeError:
        raise MatrixValidationError(
            "Matrix file must use valid UTF-8 encoding."
        ) from None

    except OSError:
        raise MatrixValidationError(
            "Unable to read the matrix file."
        ) from None

    except RecursionError:
        raise MatrixValidationError(
            "Matrix JSON nesting is too deep."
        ) from None

    except ValueError:
        raise MatrixValidationError(
            "Matrix JSON contains an unsupported value."
        ) from None

    return validate_matrix(records)


# ==========================================================
# Database seeding
# ==========================================================


def seed_matrix(
    file_path: str | Path = DEFAULT_MATRIX_PATH,
) -> dict[str, int]:
    """Validate and import the NIST matrix in one transaction.

    Existing records are matched using their unique
    subcategory codes.

    The complete input is validated before a database
    session is opened.

    Returns:
        Dictionary containing inserted, updated, and total
        processed record counts.
    """

    # Validate all records before accessing the database.
    records = load_matrix(file_path)

    inserted = 0
    updated = 0

    db = SessionLocal()

    try:
        for record in records:

            statement = select(NISTSubcategory).where(
                NISTSubcategory.code == record["code"]
            )

            existing = db.execute(
                statement
            ).scalar_one_or_none()

            if existing is None:

                subcategory = NISTSubcategory(
                    code=record["code"],
                    function=record["function"],
                    category=record["category"],
                    description=record["description"],
                    target_tier=record["target_tier"],
                )

                db.add(subcategory)

                inserted += 1

            else:

                existing.function = record["function"]
                existing.category = record["category"]
                existing.description = record["description"]
                existing.target_tier = record["target_tier"]

                updated += 1

        # Commit only after all records have been processed.
        db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

    return {
        "inserted": inserted,
        "updated": updated,
        "total": inserted + updated,
    }


# ==========================================================
# Command-line interface
# ==========================================================


def main(argv: list[str] | None = None) -> int:
    """Execute the NIST matrix seeder from the command line."""

    parser = argparse.ArgumentParser(
        description=(
            "Validate and seed the GovernX NIST CSF 2.0 matrix."
        )
    )

    parser.add_argument(
        "file",
        nargs="?",
        type=Path,
        default=DEFAULT_MATRIX_PATH,
        help="Path to the NIST matrix JSON file.",
    )

    parser.add_argument(
        "--validate-only",
        action="store_true",
        help="Validate the matrix without writing to the database.",
    )

    args = parser.parse_args(argv)

    try:
        if args.validate_only:

            records = load_matrix(args.file)

            print("===== NIST MATRIX VALIDATION =====")
            print("Validation: PASS")
            print(f"Validated records: {len(records)}")
            print("Database writes: None")

            return 0

        result = seed_matrix(args.file)

    except MatrixValidationError as exc:

        print(
            f"Matrix validation failed: {exc}",
            file=sys.stderr,
        )

        return 1

    except SQLAlchemyError:

        print(
            "Database seeding failed. "
            "No successful import was confirmed.",
            file=sys.stderr,
        )

        return 1

    print("===== GOVERNX NIST MATRIX SEEDING =====")
    print(f"Inserted: {result['inserted']}")
    print(f"Updated: {result['updated']}")
    print(f"Total processed: {result['total']}")
    print("Result: SUCCESS")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
