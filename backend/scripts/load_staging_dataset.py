#!/usr/bin/env python3
"""Load synthetic staging data using GovernX's real ingestion logic."""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.schemas import IngestRequest
from app.api.ingest import ingest_scan


STAGING_PATH = ROOT / "data" / "staging_dataset.json"
STAGING_DB_PATH = ROOT / "governx_staging.db"


def ensure_staging_database() -> None:
    """Prevent synthetic data from entering a non-staging database."""

    url = make_url(settings.DATABASE_URL)

    if url.get_backend_name() != "sqlite":
        raise RuntimeError(
            "Staging loader requires an isolated SQLite database."
        )

    if not url.database:
        raise RuntimeError(
            "Staging database path is missing."
        )

    actual_path = Path(url.database).resolve()
    expected_path = STAGING_DB_PATH.resolve()

    if (
        actual_path != expected_path
        or STAGING_DB_PATH.is_symlink()
        or url.query
    ):
        raise RuntimeError(
            "Unsafe database destination. "
            "Use the dedicated governx_staging.db database."
        )

    if STAGING_DB_PATH.exists():
        if STAGING_DB_PATH.stat().st_nlink != 1:
            raise RuntimeError(
                "Staging database must not be hard-linked."
            )


def load_staging_dataset():
    """Validate and ingest the synthetic staging dataset."""

    ensure_staging_database()

    raw = json.loads(
        STAGING_PATH.read_text(encoding="utf-8")
    )

    payload = IngestRequest.model_validate(raw)

    with SessionLocal() as db:
        return ingest_scan(payload, db)


def main() -> int:
    """Execute the staging loader and return an exit status."""

    print("=== GovernX Staging Dataset Loader ===")
    print(f"Dataset: {STAGING_PATH}")

    try:
        result = load_staging_dataset()

    except ValidationError as exc:
        print(
            f"ERROR: Dataset validation failed "
            f"({exc.error_count()} errors).",
            file=sys.stderr,
        )
        return 1

    except HTTPException as exc:
        print(
            f"ERROR: Ingestion failed "
            f"(HTTP {exc.status_code}).",
            file=sys.stderr,
        )
        return 1

    except (OSError, ValueError, RuntimeError) as exc:
        print(
            f"ERROR: {exc}",
            file=sys.stderr,
        )
        return 1

    except Exception:
        print(
            "ERROR: Unexpected staging ingestion failure.",
            file=sys.stderr,
        )
        return 1

    print("Staging dataset loaded successfully.")
    print(f"Scan ID: {result.scan_id}")
    print(f"Raw checks: {result.raw_check_count}")
    print(f"Status: {result.status}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
