"""Benchmark GovernX dashboard API response times."""

import argparse
import hashlib
import json
import math
import statistics
import time
from pathlib import Path

import httpx


def percentile(values, percent):
    ordered = sorted(values)
    index = math.ceil(len(ordered) * percent / 100) - 1
    return ordered[max(0, index)]


def measure(client, endpoint):
    start = time.perf_counter()
    response = client.get(endpoint)
    elapsed = (time.perf_counter() - start) * 1000

    response.raise_for_status()

    payload = response.json()

    if not isinstance(payload, (dict, list)):
        raise RuntimeError(f"Invalid response: {endpoint}")

    digest = hashlib.sha256(
        json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()

    return elapsed, digest


def profile(client, endpoint, iterations):
    cold_ms, expected_digest = measure(client, endpoint)

    samples = []

    for _ in range(iterations):
        elapsed, digest = measure(client, endpoint)

        if digest != expected_digest:
            raise RuntimeError(
                f"Inconsistent response: {endpoint}"
            )

        samples.append(elapsed)

    p95 = percentile(samples, 95)

    return {
        "endpoint": endpoint,
        "requests": iterations + 1,
        "cold_ms": round(cold_ms, 3),
        "mean_ms": round(statistics.mean(samples), 3),
        "median_ms": round(statistics.median(samples), 3),
        "p95_ms": round(p95, 3),
        "p99_ms": round(percentile(samples, 99), 3),
        "min_ms": round(min(samples), 3),
        "max_ms": round(max(samples), 3),
        "under_100ms": sum(x < 100 for x in samples),
        "target_pass": p95 < 100,
        "response_sha256": expected_digest,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)

    parser.add_argument(
        "--base-url",
        default="http://127.0.0.1:8013",
    )

    parser.add_argument(
        "--iterations",
        type=int,
        default=30,
    )

    parser.add_argument(
        "--scan-id",
        type=int,
        default=20,
    )

    parser.add_argument(
        "--output",
        type=Path,
        required=True,
    )

    args = parser.parse_args()

    if args.iterations < 1:
        parser.error("Iterations must be positive.")

    endpoints = [
        "/api/v1/pillars",
        "/api/v1/findings",
        "/api/v1/findings?status=fail",
        "/api/v1/gaps",
        "/api/v1/history",
        f"/api/v1/drift/{args.scan_id}",
    ]

    results = []

    with httpx.Client(
        base_url=args.base_url,
        timeout=30.0,
        trust_env=False,
    ) as client:

        client.get("/health").raise_for_status()

        for endpoint in endpoints:
            result = profile(
                client,
                endpoint,
                args.iterations,
            )

            results.append(result)

            print(
                f"{endpoint:38} "
                f"mean={result['mean_ms']:8.2f} ms "
                f"p95={result['p95_ms']:8.2f} ms "
                f"max={result['max_ms']:8.2f} ms "
                f"{'PASS' if result['target_pass'] else 'FAIL'}",
                flush=True,
            )

    args.output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    args.output.write_text(
        json.dumps(results, indent=2),
        encoding="utf-8",
    )

    print(f"\nReport saved: {args.output}")


if __name__ == "__main__":
    main()
