#!/usr/bin/env python3
"""Days 14-15: Live end-to-end Mapping Audit."""

import sys
from datetime import datetime, timezone
from pathlib import Path

import json
import urllib.error
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8000/api/v1"
REPORT_PATH = ROOT / "logs" / "mid_project_audit_report.json"

ASSET_ID = "audit-iam-user-01"
ASSET_NAME = "svc-account-01"
NIST_CODE = "PR.AA-01"

BASELINE = {
    "source": "aws_scanner",
    "checks": [{
        "asset_external_id": ASSET_ID,
        "asset_name": ASSET_NAME,
        "asset_type": "aws_iam_user",
        "source_system": "aws",
        "nist_code": NIST_CODE,
        "status": "pass",
        "details": "MFA enabled.",
    }],
}

DRIFTED = {
    "source": "aws_scanner",
    "checks":[{
        "asset_external_id": ASSET_ID,
        "asset_name": ASSET_NAME,
        "asset_type": "aws_iam_user",
        "source_system": "aws",
        "nist_code": NIST_CODE,
        "status": "fail",
        "details": "MFA device removed - drift detected.",
    }],
}

results = []


def request(method, path, payload=None, params=None):
    url = f"{BASE_URL}{path}"
    if params:
        url += "?" + urllib.parse.urlencode(params)

    data = None if payload is None else json.dumps(payload).encode()
    headers = {"Content-Type": "application/json"} if data else {}

    req = urllib.request.Request(
        url, data=data, headers=headers, method=method
    )

    try:
        with urllib.request.urlopen(req, timeout=15) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as exc:
        body = exc.read().decode()
        raise AssertionError(
            f"{method} {url}: HTTP {exc.code}: {body}"
        ) from exc
    except urllib.error.URLError as exc:
        raise AssertionError(
            f"Cannot connect to API at {url}: {exc}"
        ) from exc


def run_step(name, function):
    print(f"\n[{name}]")
    try:
        detail = function()
        results.append({
            "step": name,
            "passed": True,
            "detail": detail,
            "error": None,
        })
        print("  -> PASS")
        return detail
    except Exception as exc:
        results.append({
            "step": name,
            "passed": False,
            "detail": {},
            "error": str(exc),
        })
        print(f"  -> FAIL: {exc}")
        raise


def main():
    print("MID-PROJECT AUDIT: Live Mapping Audit Simulation")
    print(f"Started: {datetime.now(timezone.utc).isoformat()}")

    try:
        baseline = run_step(
            "1. Ingest baseline scan (control PASSING)",
            lambda: request("POST", "/ingest", payload=BASELINE),
        )
        assert baseline["risk_recalculated"] is False
        baseline_scan_id = baseline["scan_id"]

        baseline_pillars = run_step(
            "2. Capture baseline Protect maturity",
            lambda: request("GET", "/pillars"),
        )
        baseline_protect = next(
            p for p in baseline_pillars if p["function"] == "Protect"
        )
        assert baseline_protect["pass_rate"] == 100.0

        drifted = run_step(
            "3. Ingest drifted scan (MFA NOW FAILING)",
            lambda: request("POST", "/ingest", payload=DRIFTED),
        )
        assert drifted["risk_recalculated"] is True
        assert drifted["annualized_loss_expectancy"] > 0
        assert drifted["value_at_risk"] > 0
        drifted_scan_id = drifted["scan_id"]

        def check_pillars():
            pillars = request("GET", "/pillars")
            protect = next(
                p for p in pillars if p["function"] == "Protect"
            )
            assert protect["pass_rate"] < baseline_protect["pass_rate"]
            return protect

        run_step(
            "4. Confirm Protect score drops immediately",
            check_pillars,
        )

        def check_drift():
            body = request("GET", f"/drift/{drifted_scan_id}")
            assert body["newly_failed_count"] == 1
            assert any(
                event["nist_code"] == NIST_CODE
                and event["asset_name"] == ASSET_NAME
                for event in body["events"]
            )
            return body

        run_step(
            "5. Confirm drift detection identifies newly failed control",
            check_drift,
        )

        def check_findings():
            body = request("GET", "/findings", params={"status": "fail"})
            assert any(
                item["asset_name"] == ASSET_NAME
                and item["nist_code"] == NIST_CODE
                for item in body["results"]
            )
            return {"matching_finding": ASSET_NAME}

        run_step(
            "6. Confirm findings reflect current failure",
            check_findings,
        )

        def check_gaps():
            gaps = request("GET", "/gaps")
            protect = next(
                gap for gap in gaps if gap["function"] == "Protect"
            )
            assert protect["gap"] > 0
            return protect

        run_step(
            "7. Confirm Protect gap has increased",
            check_gaps,
        )

    except Exception:
        pass

    all_passed = len(results) == 7 and all(
        result["passed"] for result in results
    )

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "overall_result": "PASS" if all_passed else "FAIL",
        "baseline_scan_id": locals().get("baseline_scan_id"),
        "drifted_scan_id": locals().get("drifted_scan_id"),
        "steps": results,
    }

    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2))

    print("\n" + "=" * 55)
    print(f"MID-PROJECT MILESTONE: {'PASS' if all_passed else 'FAIL'}")
    print("=" * 55)
    print(f"Report: {REPORT_PATH}")

    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())
