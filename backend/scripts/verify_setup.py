"""Automated development setup verification for GovernX.

Run from the backend directory:

    python scripts/verify_setup.py

Exit codes:
    0: All verification checks passed.
    1: One or more verification checks failed.
"""

from __future__ import annotations

import importlib
import json
import subprocess
import sys

from importlib.metadata import version
from pathlib import Path
from typing import Callable


BACKEND_ROOT = Path(__file__).resolve().parents[1]

# Support direct execution from the scripts directory.
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


EXPECTED_DEPENDENCIES = {
    "fastapi": "0.168.3",
    "starlette": "1.11.0",
    "uvicorn": "0.30.6",
    "pydantic": "2.9.2",
    "pydantic-settings": "2.5.2",
    "pytest": "9.2.0",
    "httpx": "0.27.2",
    "setuptools": "84.2.1",
}


REQUIRED_FILES = (
    "README.md",
    "requirements.txt",
    "requirements.lock.txt",
    "app/__init__.py",
    "app/main.py",
    "app/core/__init__.py",
    "app/core/config.py",
    "app/models/__init__.py",
    "app/models/schemas.py",
    "scripts/verify_setup.py",
    "tests/test_day1_setup.py",
)


REQUIRED_DIRECTORIES = (
    "app",
    "app/core",
    "app/models",
    "scripts",
    "tests",
)


DEFAULT_CORS_ORIGINS = (
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
)


EXPECTED_REDOC_JS_URL = (
    "https://cdn.jsdelivr.net/npm/"
    "redoc@2.1.5/bundles/redoc.standalone.js"
)


class VerificationError(Exception):
    """Raised when a verification requirement is not satisfied."""


def require(condition: bool, message: str) -> None:
    """Raise a verification error when a condition is false."""
    if not condition:
        raise VerificationError(message)


def check_python_version() -> None:
    """Verify the supported Python development version."""
    require(
        sys.version_info[:2] == (3, 11),
        "Python 3.11 is required for this development baseline.",
    )


def check_virtual_environment() -> None:
    """Verify that Python is running inside a virtual environment."""
    require(
        sys.prefix != sys.base_prefix,
        "No active Python virtual environment detected.",
    )

    require(
        Path(sys.prefix).resolve()
        == (BACKEND_ROOT / ".venv").resolve(),
        "Python is not using the backend .venv environment.",
    )


def check_project_files() -> None:
    """Verify required backend source and documentation files."""
    missing = [
        path
        for path in REQUIRED_FILES
        if not (BACKEND_ROOT / path).is_file()
    ]

    require(
        not missing,
        f"Missing required files: {', '.join(missing)}",
    )


def check_project_directories() -> None:
    """Verify the modular backend directory structure."""
    missing = [
        path
        for path in REQUIRED_DIRECTORIES
        if not (BACKEND_ROOT / path).is_dir()
    ]

    require(
        not missing,
        f"Missing directories: {', '.join(missing)}",
    )


def check_dependency_versions() -> None:
    """Verify installed direct dependency versions."""
    mismatches = []

    for package, expected in EXPECTED_DEPENDENCIES.items():
        installed = version(package)

        if installed != expected:
            mismatches.append(
                f"{package}: expected {expected}, "
                f"installed {installed}"
            )

    require(
        not mismatches,
        "; ".join(mismatches),
    )


def check_dependency_consistency() -> None:
    """Check installed dependency compatibility."""
    result = subprocess.run(
        [sys.executable, "-m", "pip", "check"],
        cwd=BACKEND_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )

    require(
        result.returncode == 0,
        result.stdout.strip()
        or result.stderr.strip()
        or "pip check failed.",
    )


def check_dependency_imports() -> None:
    """Verify that required Python modules can be imported."""
    modules = (
        "fastapi",
        "starlette",
        "uvicorn",
        "pydantic",
        "pydantic_settings",
        "pytest",
        "httpx",
        "setuptools",
    )

    for module in modules:
        importlib.import_module(module)


def check_configuration() -> None:
    """Verify the default development configuration."""
    from app.core.config import settings

    require(
        settings.APP_NAME == "GovernX Backend API",
        "Unexpected application name.",
    )

    require(
        settings.APP_VERSION == "0.1.0",
        "Unexpected application version.",
    )

    require(
        settings.API_PREFIX == "/api/v1",
        "Unexpected API prefix.",
    )

    require(
        settings.CORS_ORIGINS == list(DEFAULT_CORS_ORIGINS),
        "Unexpected default CORS origin configuration.",
    )


def check_health_schema() -> None:
    """Verify the valid health response contract."""
    from app.models.schemas import HealthResponse

    response = HealthResponse(
        status="ok",
        app_name="GovernX Backend API",
        version="0.1.0",
    )

    require(
        response.model_dump() == {
            "status": "ok",
            "app_name": "GovernX Backend API",
            "version": "0.1.0",
        },
        "Unexpected health response schema.",
    )


def check_schema_rejection() -> None:
    """Verify rejection of invalid health response data."""
    from pydantic import ValidationError

    from app.models.schemas import HealthResponse

    invalid_payloads = (
        {
            "status": "invalid",
            "app_name": "GovernX Backend API",
            "version": "0.1.0",
        },
        {
            "status": "ok",
            "app_name": "",
            "version": "0.1.0",
        },
        {
            "status": "ok",
            "app_name": "GovernX Backend API",
            "version": "0.1.0",
            "unexpected": True,
        },
    )

    for index, payload in enumerate(invalid_payloads, start=1):
        try:
            HealthResponse.model_validate(payload)
        except ValidationError:
            continue

        raise VerificationError(
            f"Invalid health payload {index} was accepted."
        )


def check_application_import() -> None:
    """Verify that the FastAPI application initializes."""
    from fastapi import FastAPI

    from app.main import app

    require(
        isinstance(app, FastAPI),
        "Application is not a FastAPI instance.",
    )

    require(
        app.title == "GovernX Backend API",
        "Unexpected FastAPI application title.",
    )


def check_root_endpoint() -> None:
    """Verify the root welcome endpoint."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        response = client.get("/")

        require(
            response.status_code == 200,
            "Root endpoint did not return HTTP 200.",
        )

        require(
            response.json() == {
                "message": "Welcome to the GovernX Backend API"
            },
            "Unexpected root response.",
        )


def check_health_endpoint() -> None:
    """Verify the health endpoint and response contract."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        response = client.get("/health")

        require(
            response.status_code == 200,
            "Health endpoint did not return HTTP 200.",
        )

        require(
            response.json() == {
                "status": "ok",
                "app_name": "GovernX Backend API",
                "version": "0.1.0",
            },
            "Unexpected health endpoint response.",
        )


def check_error_handling() -> None:
    """Verify unknown routes and unsupported methods."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        require(
            client.get("/nonexistent").status_code == 404,
            "Unknown endpoint did not return HTTP 404.",
        )

        require(
            client.post("/health").status_code == 405,
            "Unsupported method did not return HTTP 405.",
        )


def check_allowed_cors_origins() -> None:
    """Verify all default allowed frontend origins."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        for origin in DEFAULT_CORS_ORIGINS:
            response = client.get(
                "/health",
                headers={"Origin": origin},
            )

            require(
                response.status_code == 200,
                f"Unexpected HTTP status for {origin}.",
            )

            require(
                response.headers.get(
                    "access-control-allow-origin"
                ) == origin,
                f"Allowed origin rejected: {origin}",
            )

            require(
                response.headers.get(
                    "access-control-allow-credentials"
                ) == "true",
                f"Credential header missing for {origin}.",
            )


def check_disallowed_cors_origins() -> None:
    """Verify that unapproved origins receive no CORS permission."""
    from fastapi.testclient import TestClient

    from app.main import app

    disallowed_origins = (
        "https://untrusted.example",
        "http://localhost:9999",
        "http://localhost:5174",
        "http://localhost:5173.untrusted.example",
        "null",
    )

    with TestClient(app) as client:
        for origin in disallowed_origins:
            response = client.get(
                "/health",
                headers={"Origin": origin},
            )

            require(
                response.status_code == 200,
                f"Unexpected HTTP status for {origin}.",
            )

            require(
                "access-control-allow-origin"
                not in response.headers,
                f"Disallowed origin accepted: {origin}",
            )


def check_cors_preflight() -> None:
    """Verify allowed and disallowed CORS preflight requests."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        allowed = client.options(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": (
                    "authorization, content-type"
                ),
            },
        )

        require(
            allowed.status_code == 200,
            "Allowed CORS preflight failed.",
        )

        require(
            allowed.headers.get(
                "access-control-allow-origin"
            ) == "http://localhost:5173",
            "Allowed preflight origin header missing.",
        )

        denied = client.options(
            "/health",
            headers={
                "Origin": "https://untrusted.example",
                "Access-Control-Request-Method": "GET",
            },
        )

        require(
            denied.status_code == 400,
            "Disallowed CORS preflight was not rejected.",
        )

        require(
            "access-control-allow-origin"
            not in denied.headers,
            "Disallowed preflight received CORS permission.",
        )


def check_swagger_documentation() -> None:
    """Verify the Swagger UI HTML endpoint."""
    from fastapi.testclient import TestClient

    from app.main import app

    with TestClient(app) as client:
        response = client.get("/docs")

        require(
            response.status_code == 200,
            "Swagger UI endpoint is unavailable.",
        )

        require(
            "text/html" in response.headers.get(
                "content-type", ""
            ),
            "Swagger UI did not return HTML.",
        )

        require(
            "Swagger UI" in response.text,
            "Swagger UI HTML marker is missing.",
        )


def check_redoc_documentation() -> None:
    """Verify the custom ReDoc HTML configuration."""
    from fastapi.testclient import TestClient

    from app.main import app, REDOC_JS_URL

    with TestClient(app) as client:
        response = client.get("/redoc")

        require(
            response.status_code == 200,
            "ReDoc endpoint is unavailable.",
        )

        require(
            "text/html" in response.headers.get(
                "content-type", ""
            ),
            "ReDoc did not return HTML.",
        )

        require(
            REDOC_JS_URL == EXPECTED_REDOC_JS_URL,
            "Unexpected ReDoc JavaScript version.",
        )

        require(
            EXPECTED_REDOC_JS_URL in response.text,
            "Pinned ReDoc JavaScript URL is missing.",
        )

        require(
            "redoc@next" not in response.text,
            "Unpinned ReDoc release tag detected.",
        )

        require(
            'spec-url="/openapi.json"' in response.text,
            "ReDoc OpenAPI reference is missing.",
        )

        require(
            "fonts.googleapis.com" not in response.text,
            "Unexpected external Google Fonts dependency.",
        )

    redoc_routes = [
        route
        for route in app.routes
        if getattr(route, "path", None) == "/redoc"
    ]

    require(
        len(redoc_routes) == 1,
        "Expected exactly one direct ReDoc route.",
    )

    require(
        "GET" in (getattr(redoc_routes[0], "methods", None) or set()),
        "ReDoc route does not support GET.",
    )

    require(
        getattr(redoc_routes[0], "name", None) == "custom_redoc",
        "Unexpected ReDoc route handler.",
    )


def check_openapi_contract() -> None:
    """Verify the generated OpenAPI specification."""
    from fastapi.testclient import TestClient

    from app.core.config import settings
    from app.main import app

    with TestClient(app) as client:
        response = client.get("/openapi.json")

        require(
            response.status_code == 200,
            "OpenAPI endpoint is unavailable.",
        )

        schema = response.json()

    require(
        schema["info"]["title"] == "GovernX Backend API",
        "Unexpected OpenAPI title.",
    )

    require(
        schema["info"]["version"] == "0.1.0",
        "Unexpected OpenAPI version metadata.",
    )

    expected_routes = {
        "/": {"get"},
        "/health": {"get"},
        f"{settings.API_PREFIX}/ingest": {"post"},
        f"{settings.API_PREFIX}/pillars": {"get"},
        f"{settings.API_PREFIX}/findings": {"get"},
        f"{settings.API_PREFIX}/history": {"get"},
        f"{settings.API_PREFIX}/drift/{{scan_id}}": {"get"},
        f"{settings.API_PREFIX}/gaps": {"get"},
    }

    actual_routes = {
        path: set(operations)
        for path, operations in schema["paths"].items()
    }

    require(
        actual_routes == expected_routes,
        "Unexpected OpenAPI business routes or HTTP methods.",
    )

    health_schema = schema["components"]["schemas"][
        "HealthResponse"
    ]

    require(
        set(health_schema["required"])
        == {"status", "app_name", "version"},
        "Unexpected required health response fields.",
    )

    require(
        health_schema["additionalProperties"] is False,
        "Additional health response fields are permitted.",
    )

    require(
        health_schema["properties"]["status"]["const"] == "ok",
        "Unexpected health status constraint.",
    )

    require(
        schema == app.openapi(),
        "Served and generated OpenAPI schemas differ.",
    )


def check_readme() -> None:
    """Verify essential backend documentation."""
    text = (BACKEND_ROOT / "README.md").read_text(
        encoding="utf-8"
    )

    require(
        text.startswith("# GovernX Backend API"),
        "Unexpected README title.",
    )

    required_references = (
        "## Local Development Setup",
        "## API Endpoints",
        "## Security Considerations",
        "backend-api",
        "GOVX-D1-001",
    )

    for reference in required_references:
        require(
            reference in text,
            f"Missing README reference: {reference}",
        )

    fences = [
        line
        for line in text.splitlines()
        if line.startswith("```")
    ]

    require(
        len(fences) % 2 == 0,
        "Unbalanced README code fences.",
    )


CHECKS: tuple[tuple[str, Callable[[], None]], ...] = (
    ("Python version", check_python_version),
    ("Virtual environment", check_virtual_environment),
    ("Required project files", check_project_files),
    ("Required directories", check_project_directories),
    ("Dependency versions", check_dependency_versions),
    ("Dependency consistency", check_dependency_consistency),
    ("Dependency imports", check_dependency_imports),
    ("Application configuration", check_configuration),
    ("Health response schema", check_health_schema),
    ("Invalid schema rejection", check_schema_rejection),
    ("FastAPI application import", check_application_import),
    ("Root endpoint", check_root_endpoint),
    ("Health endpoint", check_health_endpoint),
    ("HTTP error handling", check_error_handling),
    ("Allowed CORS origins", check_allowed_cors_origins),
    ("Disallowed CORS origins", check_disallowed_cors_origins),
    ("CORS preflight requests", check_cors_preflight),
    ("Swagger documentation", check_swagger_documentation),
    ("ReDoc documentation", check_redoc_documentation),
    ("OpenAPI contract", check_openapi_contract),
    ("README documentation", check_readme),
)


def main() -> int:
    """Run all setup checks and return the process exit code."""
    results = []

    print("=" * 60)
    print("GovernX Backend API - Setup Verification")
    print("=" * 60)
    print(f"Backend directory: {BACKEND_ROOT}")
    print(f"Python version: {sys.version.split()[0]}")
    print(f"Python executable: {sys.executable}")
    print(f"Total checks: {len(CHECKS)}")
    print("-" * 60)

    for index, (name, check) in enumerate(CHECKS, start=1):
        try:
            check()
        except Exception as exc:
            results.append({
                "check": name,
                "status": "FAIL",
            })

            # Avoid printing potentially sensitive configuration
            # values from unexpected dependency exceptions.
            if isinstance(exc, VerificationError):
                detail = str(exc)
            else:
                detail = type(exc).__name__

            print(
                f"[{index:02d}/{len(CHECKS)}] "
                f"FAIL: {name} - {detail}"
            )
        else:
            results.append({
                "check": name,
                "status": "PASS",
            })

            print(
                f"[{index:02d}/{len(CHECKS)}] PASS: {name}"
            )

    passed = sum(
        result["status"] == "PASS"
        for result in results
    )

    failed = len(results) - passed

    summary = {
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "status": "PASS" if failed == 0 else "FAIL",
    }

    print("-" * 60)
    print("Verification Summary")
    print(json.dumps(summary, indent=2))
    print("-" * 60)

    if failed:
        print("GovernX setup verification: FAIL")
        return 1

    print("GovernX setup verification: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
