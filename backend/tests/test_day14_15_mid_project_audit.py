"""Days 14-15 live Mapping Audit integration test."""

import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCRIPT = ROOT / "scripts" / "mid_project_audit.py"


def server_is_running():
    try:
        with urllib.request.urlopen(
            "http://127.0.0.1:8000/health",
            timeout=1,
        ) as response:
            return response.status == 200
    except (urllib.error.URLError, TimeoutError, OSError):
        return False


@pytest.mark.skipif(
    not server_is_running(),
    reason="Start the API server to run the live audit.",
)
def test_mid_project_audit_passes_end_to_end():
    result = subprocess.run(
        [sys.executable, str(AUDIT_SCRIPT)],
        capture_output=True,
        text=True,
        timeout=60,
        cwd=ROOT,
    )

    assert result.returncode == 0, (
        result.stdout + "\n" + result.stderr
    )
    assert "MID-PROJECT MILESTONE: PASS" in result.stdout
