"""Generate deterministic synthetic data for API performance testing."""

import argparse
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, insert, select
from sqlalchemy.engine import make_url

from app.db.session import SessionLocal, engine
from app.models.models import (
    Asset,
    AssetType,
    CheckStatus,
    NISTSubcategory,
    RawCheck,
    RiskMetric,
    ScanHistory,
)
from app.services.mock_maturity_scorer import compute_maturity_tier

ASSET_COUNT = 500
SCAN_COUNT = 20
SEED = 13
SOURCE = "perf_seed"
START_TIME = datetime(2026, 1, 1)


def seed_dataset():
    rng = random.Random(SEED)

    with SessionLocal.begin() as db:
        # Refuse to modify a database containing operational data.
        for model in (Asset, ScanHistory, RawCheck, RiskMetric):
            count = db.scalar(
                select(func.count()).select_from(model)
            )
            if count:
                raise RuntimeError(
                    f"Benchmark database must be empty: {model.__name__}"
                )

        subcategories = db.scalars(
            select(NISTSubcategory).order_by(NISTSubcategory.code)
        ).all()

        if not subcategories:
            raise RuntimeError("Seed the NIST matrix first.")

        asset_types = list(AssetType)

        assets = [
            Asset(
                external_id=f"perf-asset-{i:04d}",
                name=f"perf-asset-{i:04d}",
                asset_type=rng.choice(asset_types),
                source_system=SOURCE,
                created_at=START_TIME,
            )
            for i in range(ASSET_COUNT)
        ]

        db.add_all(assets)
        db.flush()

        checks_per_scan = ASSET_COUNT * len(subcategories)

        print(f"Assets: {ASSET_COUNT}", flush=True)
        print(f"Subcategories: {len(subcategories)}", flush=True)
        print(f"Scans: {SCAN_COUNT}", flush=True)
        print(f"Checks per scan: {checks_per_scan}", flush=True)

        for scan_num in range(SCAN_COUNT):
            timestamp = START_TIME + timedelta(days=scan_num)

            scan = ScanHistory(
                source=SOURCE,
                received_at=timestamp,
                raw_check_count=checks_per_scan,
            )

            db.add(scan)
            db.flush()

            rows = []
            scoring_inputs = []

            for asset in assets:
                for subcategory in subcategories:
                    status = rng.choices(
                        [
                            CheckStatus.PASS,
                            CheckStatus.FAIL,
                            CheckStatus.NOT_APPLICABLE,
                            CheckStatus.ERROR,
                        ],
                        weights=[70, 24, 5, 1],
                    )[0]

                    rows.append({
                        "asset_id": asset.id,
                        "subcategory_id": subcategory.id,
                        "scan_id": scan.id,
                        "status": status,
                        "checked_at": timestamp,
                    })

                    scoring_inputs.append({
                        "status": status.value,
                        "target_tier": subcategory.target_tier,
                    })

            db.execute(insert(RawCheck), rows)

            db.add(RiskMetric(
                scan_id=scan.id,
                overall_maturity_tier=compute_maturity_tier(
                    scoring_inputs
                ),
                computed_at=timestamp,
            ))

            print(
                f"Scan {scan_num + 1}/{SCAN_COUNT}: "
                f"{len(rows)} checks prepared",
                flush=True,
            )

    return ASSET_COUNT * len(subcategories) * SCAN_COUNT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--benchmark-only",
        action="store_true",
        required=True,
        help="Confirm this is a disposable benchmark database.",
    )
    parser.parse_args()

    url = make_url(str(engine.url))

    if not url.database or "day13" not in url.database.lower():
        raise SystemExit(
            "Refusing to seed: database must have day13 in its path/name."
        )

    total = seed_dataset()

    print(f"Total raw checks committed: {total}")
    print("Dataset generation: SUCCESS")


if __name__ == "__main__":
    main()
