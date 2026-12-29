
"""Safe request validation responses for selected API routes."""

from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from fastapi.responses import JSONResponse
from starlette.responses import Response

from app.models.schemas import MAX_CHECKS_PER_REQUEST


# ==========================================================
# Validation response limits
# ==========================================================

MAX_REPORTED_ERRORS = 50

ALLOWED_BODY_FIELDS = frozenset({
    "source",
    "checks",
})

ALLOWED_CHECK_FIELDS = frozenset({
    "asset_external_id",
    "asset_name",
    "asset_type",
    "source_system",
    "nist_code",
    "status",
    "details",
})


# ==========================================================
# Controlled validation messages
# ==========================================================

SAFE_ERROR_MESSAGES = {
    "missing": "Required field is missing.",
    "string_type": "Expected a string.",
    "string_too_short": "String is shorter than permitted.",
    "string_too_long": "String exceeds the permitted length.",
    "string_pattern_mismatch": "Invalid field format.",
    "list_type": "Expected an array.",
    "too_short": "Array contains too few items.",
    "too_long": "Array contains too many items.",
    "enum": "Unsupported field value.",
    "literal_error": "Unsupported field value.",
    "extra_forbidden": "Unexpected field is not permitted.",
    "value_error": "Field value failed validation.",
    "model_type": "Expected a valid object.",
    "model_attributes_type": "Expected a valid object.",
    "dict_type": "Expected an object.",
    "json_invalid": "Malformed JSON request body.",
    "string_unicode": "Invalid Unicode text.",
    "int_type": "Expected an integer.",
    "bool_type": "Expected a boolean.",
    "invalid_request": "Invalid request value.",
}


# ==========================================================
# Safe validation error locations
# ==========================================================

def sanitize_location(
    location: Any,
) -> list[str | int]:
    """Return only recognized schema field locations."""

    safe_location: list[str | int] = ["body"]

    if not isinstance(location, (list, tuple)):
        return safe_location

    # Preserve only explicitly recognized path parameters.
    # Never return arbitrary user-controlled location values.
    if (
        len(location) == 2
        and location[0] == "path"
        and location[1] == "scan_id"
    ):
        return ["path", "scan_id"]

    if not location or location[0] != "body":
        return safe_location

    parts = location[1:]

    if not parts:
        return safe_location

    first = parts[0]

    if (
        not isinstance(first, str)
        or first not in ALLOWED_BODY_FIELDS
    ):
        return safe_location

    safe_location.append(first)

    if first != "checks" or len(parts) < 2:
        return safe_location

    index = parts[1]

    if (
        type(index) is not int
        or not 0 <= index < MAX_CHECKS_PER_REQUEST
    ):
        return safe_location

    safe_location.append(index)

    if len(parts) < 3:
        return safe_location

    field = parts[2]

    if (
        isinstance(field, str)
        and field in ALLOWED_CHECK_FIELDS
    ):
        safe_location.append(field)

    return safe_location


# ==========================================================
# Validation error sanitization
# ==========================================================

def sanitize_validation_errors(
    errors: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build bounded responses without raw submitted values."""

    sanitized = []

    for error in errors[:MAX_REPORTED_ERRORS]:

        error_type = error.get("type")

        if (
            not isinstance(error_type, str)
            or error_type not in SAFE_ERROR_MESSAGES
        ):
            error_type = "invalid_request"

        sanitized.append({
            "type": error_type,
            "loc": sanitize_location(
                error.get("loc")
            ),
            "msg": SAFE_ERROR_MESSAGES[error_type],
        })

    if not sanitized:

        sanitized.append({
            "type": "invalid_request",
            "loc": ["body"],
            "msg": SAFE_ERROR_MESSAGES[
                "invalid_request"
            ],
        })

    return sanitized


# ==========================================================
# Route-specific validation handling
# ==========================================================

class SafeValidationRoute(APIRoute):
    """Sanitize validation errors for selected API routes."""

    def get_route_handler(
        self,
    ) -> Callable[
        [Request],
        Coroutine[Any, Any, Response],
    ]:

        original_handler = super().get_route_handler()

        async def safe_route_handler(
            request: Request,
        ) -> Response:

            try:

                return await original_handler(
                    request
                )

            except RequestValidationError as exc:

                return JSONResponse(
                    status_code=422,
                    content={
                        "detail": sanitize_validation_errors(
                            exc.errors()
                        ),
                    },
                )

        return safe_route_handler
