"""Central application configuration for GovernX."""

import ipaddress
import re

from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_ROOT = Path(__file__).resolve().parents[2]

ENV_FILE = BACKEND_ROOT / ".env"

API_PREFIX_PATTERN = re.compile(
    r"/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*"
)

HOST_LABEL_PATTERN = re.compile(
    r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
)


def validate_origin(origin: str) -> str:
    """Validate a canonical HTTP or HTTPS browser origin."""

    if not origin:
        raise ValueError("CORS origins must not be empty.")

    if origin in {"*", "null"}:
        raise ValueError(
            "Wildcard and null CORS origins are not permitted."
        )

    if not origin.isascii():
        raise ValueError(
            "CORS origins must use ASCII hostnames."
        )

    if any(
        character.isspace()
        or ord(character) < 32
        or ord(character) == 127
        for character in origin
    ):
        raise ValueError(
            "CORS origins must not contain whitespace "
            "or control characters."
        )

    if any(character in origin for character in ("\\", "?", "#", "%")):
        raise ValueError(
            "CORS origins contain unsupported characters."
        )

    if not origin.startswith(("http://", "https://")):
        raise ValueError(
            "CORS origins must use HTTP or HTTPS."
        )

    try:
        parsed = urlsplit(origin)
        hostname = parsed.hostname
        port = parsed.port
    except ValueError:
        raise ValueError(
            "CORS origin contains an invalid URL or port."
        ) from None

    if not parsed.netloc or not hostname:
        raise ValueError(
            "CORS origins must contain a hostname."
        )

    if parsed.username is not None or parsed.password is not None:
        raise ValueError(
            "CORS origins must not contain credentials."
        )

    if parsed.path or parsed.query or parsed.fragment:
        raise ValueError(
            "CORS origins must not contain paths, "
            "queries or fragments."
        )

    if port is not None and not 1 <= port <= 65535:
        raise ValueError(
            "CORS origin port must be between 1 and 65535."
        )

    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        # Reject malformed numeric addresses.
        last_label = hostname.rsplit(".", 1)[-1]

        if (
            last_label.isdigit()
            or re.fullmatch(r"0x[0-9a-f]*", last_label)
        ):
            raise ValueError(
                "CORS origin contains an invalid IP address."
            ) from None

        if len(hostname) > 253:
            raise ValueError(
                "CORS origin hostname is too long."
            )

        labels = hostname.split(".")

        if not all(
            HOST_LABEL_PATTERN.fullmatch(label)
            for label in labels
        ):
            raise ValueError(
                "CORS origin contains an invalid hostname."
            )

        canonical_host = hostname

    else:
        if address.version == 6:
            canonical_host = f"[{address.compressed}]"
        else:
            canonical_host = str(address)

    canonical_origin = (
        f"{parsed.scheme}://{canonical_host}"
    )

    default_port = (
        80 if parsed.scheme == "http" else 443
    )

    if port is not None and port != default_port:
        canonical_origin += f":{port}"

    if origin != canonical_origin:
        raise ValueError(
            "CORS origins must use canonical browser origin format."
        )

    return origin


class Settings(BaseSettings):
    """Validated configuration settings for the backend API."""

    APP_NAME: str = "GovernX Backend API"
    APP_VERSION: str = "0.1.0"
    API_PREFIX: str = "/api/v1"

    DATABASE_URL: str = (
        f"sqlite:///{BACKEND_ROOT / 'governx.db'}"
    )

    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5173",
        ]
    )

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
        validate_default=True,
        validate_assignment=True,
        hide_input_in_errors=True,
    )

    @field_validator("APP_NAME", "APP_VERSION")
    @classmethod
    def validate_metadata(cls, value: str) -> str:
        """Reject empty or malformed application metadata."""

        if "<" in value or ">" in value:
            raise ValueError(
                "Application metadata must not contain HTML angle brackets."
            )

        if not value.strip():
            raise ValueError(
                "Application metadata must not be empty."
            )

        if value != value.strip():
            raise ValueError(
                "Application metadata must not contain "
                "leading or trailing whitespace."
            )

        if any(
            ord(character) < 32
            or ord(character) == 127
            for character in value
        ):
            raise ValueError(
                "Application metadata must not contain "
                "control characters."
            )

        return value

    @field_validator("API_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        """Require a consistent API route prefix."""

        if not API_PREFIX_PATTERN.fullmatch(value):
            raise ValueError(
                "API prefix must begin with a slash and contain "
                "valid path segments without a trailing slash."
            )

        return value

    @field_validator("CORS_ORIGINS")
    @classmethod
    def validate_cors_origins(
        cls,
        origins: list[str],
    ) -> list[str]:
        """Validate the explicit browser origin allowlist."""

        validated = [
            validate_origin(origin)
            for origin in origins
        ]

        if len(validated) != len(set(validated)):
            raise ValueError(
                "Duplicate CORS origins are not permitted."
            )

        return validated


settings = Settings()
