"""Permanent Day 1 regression tests for the GovernX Backend API."""

import json
import os
import subprocess
import sys


import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.core.config import (
    BACKEND_ROOT,
    ENV_FILE,
    Settings,
    settings,
)
from app.main import REDOC_JS_URL, app
from app.models.schemas import HealthResponse


EXPECTED_APP_NAME = "GovernX Backend API"
EXPECTED_APP_VERSION = "0.1.0"
EXPECTED_API_PREFIX = "/api/v1"

EXPECTED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
]

EXPECTED_HEALTH_RESPONSE = {
    "status": "ok",
    "app_name": EXPECTED_APP_NAME,
    "version": EXPECTED_APP_VERSION,
}

EXPECTED_REDOC_JS_URL = (
    "https://cdn.jsdelivr.net/npm/"
    "redoc@2.1.5/bundles/redoc.standalone.js"
)

CONFIGURATION_KEYS = (
    "APP_NAME",
    "APP_VERSION",
    "API_PREFIX",
    "CORS_ORIGINS",
)


VALID_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "https://frontend.example.com",
    "https://frontend.example.com:8443",
    "http://192.168.10.10:8080",
    "http://[::1]:5173",
    "https://example.com",
    "http://example.com:65535",
]


INVALID_ORIGINS = [
    "*",
    "null",
    "",
    " ",
    "ftp://example.com",
    "javascript:alert(1)",
    "example.com",
    "//example.com",
    "https://example.com/",
    "https://example.com/admin",
    "https://example.com?token=123",
    "https://example.com#section",
    "https://user:password@example.com",
    "http://localhost:99999",
    "http://localhost:0",
    "http://localhost:-1",
    "http://localhost:abc",
    "http://localhost:",
    "https://*.example.com",
    "https://example..com",
    "https://-example.com",
    "https://example-.com",
    "https://example.com ",
    " https://example.com",
    "https://example.com\n",
    "http://999.999.999.999",
    "http://127.1",
    "http://[::1",
    "https://EXAMPLE.COM",
    "https://example.com:443",
    "http://example.com:80",
    "https://example.com?",
    "https://example.com#",
    "https://example.com\\admin",
    "https://%65xample.com",
]


DISALLOWED_REQUEST_ORIGINS = [
    "https://untrusted.example",
    "http://localhost:9999",
    "http://localhost:5174",
    "http://localhost:5173.untrusted.example",
    "null",
]


@pytest.fixture
def client():
    """Provide an isolated in-process API test client."""

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def clean_environment(monkeypatch):
    """Remove configuration overrides for isolated settings tests."""

    for key in CONFIGURATION_KEYS:
        monkeypatch.delenv(key, raising=False)

    return monkeypatch


# ============================================================
# Application configuration tests
# ============================================================


def test_default_configuration(clean_environment):
    configuration = Settings(_env_file=None)

    assert configuration.APP_NAME == EXPECTED_APP_NAME
    assert configuration.APP_VERSION == EXPECTED_APP_VERSION
    assert configuration.API_PREFIX == EXPECTED_API_PREFIX
    assert configuration.CORS_ORIGINS == EXPECTED_ORIGINS


def test_default_origins_are_independent(clean_environment):
    first = Settings(_env_file=None)
    second = Settings(_env_file=None)

    first.CORS_ORIGINS.append("https://example.com")

    assert second.CORS_ORIGINS == EXPECTED_ORIGINS


@pytest.mark.parametrize("origin", VALID_ORIGINS)
def test_valid_cors_origin(origin, clean_environment):
    configuration = Settings(
        _env_file=None,
        CORS_ORIGINS=[origin],
    )

    assert configuration.CORS_ORIGINS == [origin]


@pytest.mark.parametrize("origin", INVALID_ORIGINS)
def test_invalid_cors_origin(origin, clean_environment):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            CORS_ORIGINS=[origin],
        )


def test_duplicate_cors_origins_rejected(clean_environment):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            CORS_ORIGINS=[
                "http://localhost:5173",
                "http://localhost:5173",
            ],
        )


def test_empty_cors_allowlist_permitted(clean_environment):
    configuration = Settings(
        _env_file=None,
        CORS_ORIGINS=[],
    )

    assert configuration.CORS_ORIGINS == []


@pytest.mark.parametrize(
    "value",
    [
        123,
        None,
        "*",
        [123],
        {"origin": "https://example.com"},
    ],
)
def test_invalid_cors_allowlist_type(
    value,
    clean_environment,
):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            CORS_ORIGINS=value,
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("APP_NAME", ""),
        ("APP_NAME", "   "),
        ("APP_NAME", " GovernX"),
        ("APP_NAME", "GovernX "),
        ("APP_NAME", "GovernX\nAPI"),
        ("APP_NAME", "GovernX\x00"),
        ("APP_VERSION", ""),
        ("APP_VERSION", "   "),
        ("APP_VERSION", "0.1\n"),
    ],
)
def test_invalid_application_metadata(
    field,
    value,
    clean_environment,
):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            **{field: value},
        )


@pytest.mark.parametrize(
    "prefix",
    [
        "",
        "api/v1",
        "/api/v1/",
        "/api/v1?x=1",
        "/api/v1#section",
        "/api//v1",
        "/api/../v1",
        "/api/./v1",
        "/api/v 1",
        "/",
        "/api/%2e%2e",
    ],
)
def test_invalid_api_prefix(prefix, clean_environment):
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            API_PREFIX=prefix,
        )


@pytest.mark.parametrize(
    "prefix",
    [
        "/api/v1",
        "/api/v2",
        "/api",
        "/api/internal/v1",
        "/api/risk-engine",
    ],
)
def test_valid_api_prefix(prefix, clean_environment):
    configuration = Settings(
        _env_file=None,
        API_PREFIX=prefix,
    )

    assert configuration.API_PREFIX == prefix


def test_valid_custom_metadata(clean_environment):
    configuration = Settings(
        _env_file=None,
        APP_NAME="GovernX Test API",
        APP_VERSION="1.0.0-beta",
    )

    assert configuration.APP_NAME == "GovernX Test API"
    assert configuration.APP_VERSION == "1.0.0-beta"


# ============================================================
# Environment and dotenv configuration tests
# ============================================================


def test_environment_overrides(clean_environment):
    clean_environment.setenv(
        "APP_NAME",
        "GovernX Environment API",
    )

    clean_environment.setenv(
        "APP_VERSION",
        "0.2.0",
    )

    clean_environment.setenv(
        "API_PREFIX",
        "/api/v2",
    )

    clean_environment.setenv(
        "CORS_ORIGINS",
        json.dumps(["https://frontend.example.com"]),
    )

    configuration = Settings(_env_file=None)

    assert configuration.APP_NAME == "GovernX Environment API"
    assert configuration.APP_VERSION == "0.2.0"
    assert configuration.API_PREFIX == "/api/v2"
    assert configuration.CORS_ORIGINS == [
        "https://frontend.example.com"
    ]


def test_unsafe_environment_origin_rejected(
    clean_environment,
):
    clean_environment.setenv(
        "CORS_ORIGINS",
        '["*"]',
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_absolute_environment_file_path():
    assert ENV_FILE.is_absolute()
    assert ENV_FILE == BACKEND_ROOT / ".env"
    assert Settings.model_config["env_file"] == ENV_FILE


def test_dotenv_loading(tmp_path, clean_environment):
    env_file = tmp_path / ".env"

    env_file.write_text(
        'APP_NAME="GovernX Dotenv API"\n'
        'APP_VERSION="0.3.0"\n'
        'API_PREFIX="/api/v3"\n'
        'CORS_ORIGINS=["https://frontend.example.com"]\n',
        encoding="utf-8",
    )

    configuration = Settings(_env_file=env_file)

    assert configuration.APP_NAME == "GovernX Dotenv API"
    assert configuration.APP_VERSION == "0.3.0"
    assert configuration.API_PREFIX == "/api/v3"
    assert configuration.CORS_ORIGINS == [
        "https://frontend.example.com"
    ]


def test_environment_overrides_dotenv(
    tmp_path,
    clean_environment,
):
    env_file = tmp_path / ".env"

    env_file.write_text(
        'APP_NAME="GovernX Dotenv API"\n',
        encoding="utf-8",
    )

    clean_environment.setenv(
        "APP_NAME",
        "GovernX Environment API",
    )

    configuration = Settings(_env_file=env_file)

    assert configuration.APP_NAME == "GovernX Environment API"


def test_constructor_overrides_environment(
    clean_environment,
):
    clean_environment.setenv(
        "APP_NAME",
        "GovernX Environment API",
    )

    configuration = Settings(
        _env_file=None,
        APP_NAME="GovernX Constructor API",
    )

    assert configuration.APP_NAME == "GovernX Constructor API"


def test_invalid_dotenv_configuration(
    tmp_path,
    clean_environment,
):
    env_file = tmp_path / ".env"

    env_file.write_text(
        'CORS_ORIGINS=["*"]\n',
        encoding="utf-8",
    )

    with pytest.raises(ValidationError):
        Settings(_env_file=env_file)


def test_configuration_independent_of_working_directory(
    tmp_path,
    clean_environment,
):
    before = Settings().model_dump()

    clean_environment.chdir(tmp_path)

    after = Settings().model_dump()

    assert before == after


def test_invalid_configuration_prevents_application_import():
    environment = os.environ.copy()

    for key in CONFIGURATION_KEYS:
        environment.pop(key, None)

    environment["CORS_ORIGINS"] = '["*"]'

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.main import app",
        ],
        cwd=BACKEND_ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode == 1
    assert "ValidationError" in result.stderr
    assert "CORS_ORIGINS" in result.stderr


# ============================================================
# Pydantic response schema tests
# ============================================================


def test_valid_health_response_schema():
    response = HealthResponse(
        **EXPECTED_HEALTH_RESPONSE
    )

    assert response.model_dump() == EXPECTED_HEALTH_RESPONSE


def test_health_response_json_serialization():
    response = HealthResponse(
        **EXPECTED_HEALTH_RESPONSE
    )

    assert json.loads(
        response.model_dump_json()
    ) == EXPECTED_HEALTH_RESPONSE


@pytest.mark.parametrize(
    "payload",
    [
        {
            "status": "invalid",
            "app_name": EXPECTED_APP_NAME,
            "version": EXPECTED_APP_VERSION,
        },
        {
            "status": "ok",
            "version": EXPECTED_APP_VERSION,
        },
        {
            "status": "ok",
            "app_name": "",
            "version": EXPECTED_APP_VERSION,
        },
        {
            "status": "ok",
            "app_name": EXPECTED_APP_NAME,
            "version": "",
        },
        {
            "status": "ok",
            "app_name": 123,
            "version": EXPECTED_APP_VERSION,
        },
        {
            **EXPECTED_HEALTH_RESPONSE,
            "unexpected": True,
        },
        {
            "status": "ok",
            "app_name": EXPECTED_APP_NAME,
            "version": None,
        },
    ],
)
def test_invalid_health_response_schema(payload):
    with pytest.raises(ValidationError):
        HealthResponse.model_validate(payload)


def test_health_response_json_schema():
    schema = HealthResponse.model_json_schema()

    assert set(schema["required"]) == {
        "status",
        "app_name",
        "version",
    }

    assert schema["additionalProperties"] is False

    assert schema["properties"]["status"]["const"] == "ok"

    assert schema["properties"]["app_name"]["minLength"] == 1

    assert schema["properties"]["version"]["minLength"] == 1


# ============================================================
# FastAPI application and endpoint tests
# ============================================================


def test_application_initialization():
    assert isinstance(app, FastAPI)
    assert app.title == EXPECTED_APP_NAME
    assert app.version == EXPECTED_APP_VERSION


def test_root_endpoint(client):
    response = client.get("/")

    assert response.status_code == 200

    assert response.json() == {
        "message": "Welcome to the GovernX Backend API"
    }


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == EXPECTED_HEALTH_RESPONSE


@pytest.mark.parametrize("path", ["/", "/health"])
def test_json_response_content_type(client, path):
    response = client.get(path)

    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "application/json"
    )


def test_nonexistent_endpoint(client):
    response = client.get("/nonexistent")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


@pytest.mark.parametrize(
    "method",
    ["POST", "PUT", "PATCH", "DELETE"],
)
def test_unsupported_health_methods(client, method):
    response = client.request(method, "/health")

    assert response.status_code == 405


def test_health_response_matches_settings(client):
    response = client.get("/health")

    assert response.json()["app_name"] == settings.APP_NAME
    assert response.json()["version"] == settings.APP_VERSION


# ============================================================
# CORS middleware tests
# ============================================================


@pytest.mark.parametrize("origin", EXPECTED_ORIGINS)
def test_allowed_cors_origin(client, origin):
    response = client.get(
        "/health",
        headers={"Origin": origin},
    )

    assert response.status_code == 200

    assert response.headers[
        "access-control-allow-origin"
    ] == origin

    assert response.headers[
        "access-control-allow-credentials"
    ] == "true"

    assert "origin" in response.headers.get(
        "vary", ""
    ).lower()


@pytest.mark.parametrize(
    "origin",
    DISALLOWED_REQUEST_ORIGINS,
)
def test_disallowed_cors_origin(client, origin):
    response = client.get(
        "/health",
        headers={"Origin": origin},
    )

    assert response.status_code == 200

    assert "access-control-allow-origin" not in response.headers


def test_request_without_origin(client):
    response = client.get("/health")

    assert response.status_code == 200

    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("origin", EXPECTED_ORIGINS)
def test_allowed_cors_preflight(client, origin):
    response = client.options(
        "/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": (
                "authorization, content-type"
            ),
        },
    )

    assert response.status_code == 200

    assert response.headers[
        "access-control-allow-origin"
    ] == origin

    assert response.headers[
        "access-control-allow-credentials"
    ] == "true"

    assert "GET" in response.headers[
        "access-control-allow-methods"
    ]

    allowed_headers = response.headers[
        "access-control-allow-headers"
    ].lower()

    assert "authorization" in allowed_headers
    assert "content-type" in allowed_headers


@pytest.mark.parametrize(
    "origin",
    DISALLOWED_REQUEST_ORIGINS,
)
def test_disallowed_cors_preflight(client, origin):
    response = client.options(
        "/health",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 400

    assert "access-control-allow-origin" not in response.headers


# ============================================================
# Swagger, ReDoc and OpenAPI documentation tests
# ============================================================


def test_swagger_ui(client):
    response = client.get("/docs")

    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "text/html"
    )

    assert "Swagger UI" in response.text


def test_redoc_endpoint(client):
    response = client.get("/redoc")

    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "text/html"
    )

    assert "ReDoc" in response.text


def test_redoc_javascript_version(client):
    response = client.get("/redoc")

    assert REDOC_JS_URL == EXPECTED_REDOC_JS_URL
    assert EXPECTED_REDOC_JS_URL in response.text
    assert "redoc@next" not in response.text


def test_redoc_openapi_reference(client):
    response = client.get("/redoc")

    assert 'spec-url="/openapi.json"' in response.text


def test_redoc_external_google_fonts_disabled(client):
    response = client.get("/redoc")

    assert "fonts.googleapis.com" not in response.text


def test_no_duplicate_redoc_routes():
    """Ensure exactly one direct ReDoc route is registered."""

    routes = [
        route
        for route in app.routes
        if getattr(route, "path", None) == "/redoc"
    ]

    assert len(routes) == 1
    assert "GET" in routes[0].methods
    assert routes[0].name == "custom_redoc"


def test_openapi_endpoint(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200

    assert response.headers["content-type"].startswith(
        "application/json"
    )


def test_openapi_metadata(client):
    schema = client.get("/openapi.json").json()

    assert schema["info"]["title"] == EXPECTED_APP_NAME
    assert schema["info"]["version"] == EXPECTED_APP_VERSION

    assert "NIST CSF 2.0" in schema["info"]["description"]



def test_openapi_route_integrity(client):
    """Verify the expected GovernX API route contract."""

    response = client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    paths = schema["paths"]

    ingestion_path = f"{EXPECTED_API_PREFIX}/ingest"

    assert set(paths) == {
        "/",
        "/health",
        ingestion_path,
        f"{EXPECTED_API_PREFIX}/pillars",
        f"{EXPECTED_API_PREFIX}/findings",
        f"{EXPECTED_API_PREFIX}/history",
        f"{EXPECTED_API_PREFIX}/drift/{{scan_id}}",
        f"{EXPECTED_API_PREFIX}/gaps",
    }

    assert set(paths["/"]) == {"get"}

    assert set(paths["/health"]) == {"get"}

    assert set(paths[ingestion_path]) == {"post"}

    assert set(
        paths[f"{EXPECTED_API_PREFIX}/history"]
    ) == {"get"}

    assert set(
        paths[f"{EXPECTED_API_PREFIX}/drift/{{scan_id}}"]
    ) == {"get"}

    assert set(
        paths[f"{EXPECTED_API_PREFIX}/gaps"]
    ) == {"get"}

    assert "/redoc" not in paths

    assert "/docs" not in paths

    assert "/openapi.json" not in paths

    assert "/docs/oauth2-redirect" not in paths

def test_openapi_health_response_contract(client):
    schema = client.get("/openapi.json").json()

    health_schema = schema["components"]["schemas"][
        "HealthResponse"
    ]

    assert set(health_schema["required"]) == {
        "status",
        "app_name",
        "version",
    }

    assert health_schema["additionalProperties"] is False

    assert health_schema["properties"]["status"]["const"] == "ok"


def test_openapi_health_schema_reference(client):
    schema = client.get("/openapi.json").json()

    response_schema = (
        schema["paths"]["/health"]["get"]
        ["responses"]["200"]["content"]
        ["application/json"]["schema"]
    )

    assert response_schema["$ref"] == (
        "#/components/schemas/HealthResponse"
    )


def test_openapi_generated_schema_consistency(client):
    served_schema = client.get("/openapi.json").json()

    assert served_schema == app.openapi()

# ---------------------------------------------------------------------------
# Additional security-sensitive configuration coverage
# ---------------------------------------------------------------------------


def test_cors_origin_rejects_non_ascii_hostname(clean_environment):
    """Reject Unicode hostnames in configured browser origins."""

    with pytest.raises(
        ValidationError,
        match="CORS origins must use ASCII hostnames",
    ):
        Settings(
            _env_file=None,
            CORS_ORIGINS=["https://café.example.com"],
        )


def test_cors_origin_rejects_missing_hostname(clean_environment):
    """Reject HTTP or HTTPS origins without a hostname."""

    with pytest.raises(
        ValidationError,
        match="CORS origins must contain a hostname",
    ):
        Settings(
            _env_file=None,
            CORS_ORIGINS=["https://"],
        )


def test_cors_origin_rejects_excessive_hostname_length(
    clean_environment,
):
    """Reject hostnames exceeding the maximum supported length."""

    hostname = ".".join(["a" * 63] * 4)

    assert len(hostname) == 255

    with pytest.raises(
        ValidationError,
        match="CORS origin hostname is too long",
    ):
        Settings(
            _env_file=None,
            CORS_ORIGINS=[f"https://{hostname}"],
        )


# Final source-review security regression tests.


@pytest.mark.parametrize(
    "origin, expected",
    [
        ("http://0x7f000001", False),
        ("http://0x7f.0.0.1", False),
        ("http://127.0.0.0x1", False),
        ("http://2130706433", False),
        ("http://0177.0.0.1", False),
        ("http://0x", False),
        ("http://example.0x123", False),
        ("http://127.0.0.1", True),
        ("https://frontend.example.com", True),
        ("http://[::1]:5173", True),
        ("https://0xexample.com", True),
        ("http://localhost:5173", True),
    ],
)
def test_final_review_hostname_validation(
    clean_environment,
    origin,
    expected,
):
    """Reject noncanonical numeric hostname representations."""
    if expected:
        configuration = Settings(
            _env_file=None,
            CORS_ORIGINS=[origin],
        )

        assert configuration.CORS_ORIGINS == [origin]

    else:
        with pytest.raises(ValidationError):
            Settings(
                _env_file=None,
                CORS_ORIGINS=[origin],
            )


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("APP_NAME", "GovernX <b>Review</b>", False),
        ("APP_NAME", "GovernX <Review", False),
        ("APP_NAME", "GovernX Review>", False),
        ("APP_VERSION", "<0.1.0>", False),
        ("APP_VERSION", "0.1.0>", False),
        ("APP_NAME", "GovernX Backend API", True),
        ("APP_NAME", "GovernX Compliance & Risk API", True),
        ("APP_VERSION", "0.1.0", True),
        ("APP_VERSION", "0.2.0-beta", True),
    ],
)
def test_final_review_metadata_validation(
    clean_environment,
    field,
    value,
    expected,
):
    """Reject HTML angle brackets in application metadata."""
    if expected:
        configuration = Settings(
            _env_file=None,
            **{field: value},
        )

        assert getattr(configuration, field) == value

    else:
        with pytest.raises(
            ValidationError,
            match="HTML angle brackets",
        ):
            Settings(
                _env_file=None,
                **{field: value},
            )


@pytest.mark.parametrize(
    "field, value, expected",
    [
        ("CORS_ORIGINS", ["*"], False),
        ("CORS_ORIGINS", ["null"], False),
        ("CORS_ORIGINS", ["http://0x7f000001"], False),
        ("APP_NAME", "<b>Review</b>", False),
        ("APP_VERSION", "", False),
        ("API_PREFIX", "api/v1", False),
        (
            "CORS_ORIGINS",
            ["https://frontend.example.com"],
            True,
        ),
        ("APP_NAME", "GovernX Test API", True),
        ("APP_VERSION", "0.2.0", True),
        ("API_PREFIX", "/api/v2", True),
    ],
)
def test_final_review_assignment_validation(
    clean_environment,
    field,
    value,
    expected,
):
    """Validate reassignment and preserve valid configuration."""
    configuration = Settings(_env_file=None)
    before = configuration.model_dump()

    if expected:
        setattr(configuration, field, value)

        assert getattr(configuration, field) == value

    else:
        with pytest.raises(ValidationError):
            setattr(configuration, field, value)

        assert configuration.model_dump() == before


def test_final_review_unsafe_metadata_startup(
    clean_environment,
    monkeypatch,
):
    """Reject unsafe metadata before application initialization."""
    import os
    import subprocess
    import sys

    monkeypatch.setenv(
        "APP_NAME",
        "GovernX <b>Review</b>",
    )

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.main import app",
        ],
        env=os.environ.copy(),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )

    assert result.returncode != 0
    assert "HTML angle brackets" in result.stderr


def test_final_review_dependency_imports():
    """Ensure the setup verifier checks all direct dependencies."""
    from unittest.mock import patch

    from scripts.verify_setup import check_dependency_imports

    expected = [
        "fastapi",
        "starlette",
        "uvicorn",
        "pydantic",
        "pydantic_settings",
        "pytest",
        "httpx",
        "setuptools",
    ]

    with patch(
        "scripts.verify_setup.importlib.import_module"
    ) as mocked_import:

        check_dependency_imports()

        actual = [
            call.args[0]
            for call in mocked_import.call_args_list
        ]

    assert actual == expected
