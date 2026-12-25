#!/usr/bin/env bash

# GovernX Day 6 - Local mock API server.
# Uses an isolated database for synthetic frontend data.

set -euo pipefail

umask 077

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
cd "$ROOT"

PYTHON="$ROOT/.venv/bin/python"
STAGING_DB="$ROOT/governx_staging.db"

if [[ ! -x "$PYTHON" ]]; then
    echo "ERROR: Python virtual environment not found."
    echo "Create the backend virtual environment first."
    exit 1
fi

# Override development database configuration.
export DATABASE_URL="sqlite:///$STAGING_DB"
export API_PREFIX="/api/v1"

# Explicit local frontend origins.
export CORS_ORIGINS='["http://localhost:3000","http://localhost:5173","http://127.0.0.1:3000","http://127.0.0.1:5173"]'

# Prevent concurrent launcher instances.
exec 9>"$ROOT/.governx_staging.lock"

if ! flock -n 9; then
    echo "ERROR: Another mock server instance is running."
    exit 1
fi

echo "========================================"
echo "       GovernX Mock API Server"
echo "========================================"
echo "Database: $STAGING_DB"
echo "Mode: Synthetic staging data"
echo ""

echo "[1/4] Preparing isolated staging database..."

# Reject unsafe database paths before resetting.
"$PYTHON" - <<'PY'
from pathlib import Path
from scripts.load_staging_dataset import (
    ensure_staging_database,
    STAGING_DB_PATH,
)

ensure_staging_database()

for suffix in ("", "-wal", "-shm", "-journal"):
    path = Path(str(STAGING_DB_PATH) + suffix)

    if path.is_symlink():
        raise RuntimeError(
            f"Unsafe symbolic link: {path.name}"
        )

    if path.exists():
        if not path.is_file():
            raise RuntimeError(
                f"Unsafe file type: {path.name}"
            )

        if path.stat().st_nlink != 1:
            raise RuntimeError(
                f"Unsafe hard link: {path.name}"
            )

print("Staging database safety check: PASS")
PY

# Delete only the dedicated staging database files.
rm -f -- \
    "$STAGING_DB" \
    "${STAGING_DB}-wal" \
    "${STAGING_DB}-shm" \
    "${STAGING_DB}-journal"

echo "[2/4] Applying database migrations..."
"$PYTHON" -m alembic upgrade head

echo "[3/4] Seeding NIST CSF 2.0 matrix..."
"$PYTHON" -m scripts.seed_nist_matrix

echo "[4/4] Loading synthetic staging dataset..."
"$PYTHON" scripts/load_staging_dataset.py

echo ""
echo "========================================"
echo "          Mock API Server Ready"
echo "========================================"
echo "Swagger:  http://127.0.0.1:8000/docs"
echo "Health:   http://127.0.0.1:8000/health"
echo "Pillars:  http://127.0.0.1:8000/api/v1/pillars"
echo "Findings: http://127.0.0.1:8000/api/v1/findings"
echo ""
echo "Press Ctrl+C to stop the server."
echo ""

exec "$PYTHON" -m uvicorn app.main:app \
    --host 127.0.0.1 \
    --port 8000
