
"""Pydantic request and response schemas for GovernX."""

import re
import unicodedata
from datetime import datetime

from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.models.models import AssetType, CheckStatus


# ==========================================================
# Ingestion validation limits
# ==========================================================

MAX_SOURCE_LENGTH = 100
MAX_EXTERNAL_ID_LENGTH = 255
MAX_ASSET_NAME_LENGTH = 255
MAX_SOURCE_SYSTEM_LENGTH = 100
MAX_NIST_CODE_LENGTH = 20
MAX_DETAILS_LENGTH = 4096
MAX_CHECKS_PER_REQUEST = 500

NIST_CODE_PATTERN = (
    r"^(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}-[0-9]{2}$"
)

NIST_CODE_REGEX = re.compile(NIST_CODE_PATTERN)


# ==========================================================
# Shared text validation
# ==========================================================


def validate_utf8_text(
    value: str,
    *,
    allow_multiline: bool = False,
) -> str:
    """Reject unsafe Unicode and unsupported control characters."""

    try:
        value.encode("utf-8", errors="strict")

    except UnicodeEncodeError:
        raise ValueError(
            "Text must contain valid UTF-8 characters."
        ) from None

    for character in value:

        if (
            allow_multiline
            and character in ("\n", "\r", "\t")
        ):
            continue

        if unicodedata.category(character) == "Cc":
            raise ValueError(
                "Text contains unsupported control characters."
            )

    return value


def validate_required_text(value: str) -> str:
    """Validate required text without silently modifying it."""

    if not value.strip():
        raise ValueError(
            "Required text must not be empty."
        )

    if value != value.strip():
        raise ValueError(
            "Leading or trailing whitespace is not permitted."
        )

    return validate_utf8_text(value)


# ==========================================================
# Existing Day 1 health response
# ==========================================================


class HealthResponse(BaseModel):
    """Response schema for the backend health-check endpoint."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    status: Literal["ok"] = Field(
        description="Current health status of the backend API.",
        examples=["ok"],
    )

    app_name: str = Field(
        min_length=1,
        description="Name of the backend application.",
        examples=["GovernX Backend API"],
    )

    version: str = Field(
        min_length=1,
        description="Current version of the backend application.",
        examples=["0.1.0"],
    )


# ==========================================================
# Individual scanner compliance check
# ==========================================================


class RawCheckInput(BaseModel):
    """Validate an individual scanner compliance result."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    asset_external_id: str = Field(
        min_length=1,
        max_length=MAX_EXTERNAL_ID_LENGTH,
        description="External asset identifier.",
        examples=["i-mock-001"],
    )

    asset_name: str = Field(
        min_length=1,
        max_length=MAX_ASSET_NAME_LENGTH,
        description="Human-readable asset name.",
        examples=["Development EC2 Instance"],
    )

    asset_type: AssetType = Field(
        strict=False,
        description="Supported infrastructure or identity asset type.",
        examples=["aws_ec2"],
    )

    source_system: str = Field(
        min_length=1,
        max_length=MAX_SOURCE_SYSTEM_LENGTH,
        description="Asset identity namespace.",
        examples=["aws"],
    )

    nist_code: str = Field(
        min_length=1,
        max_length=MAX_NIST_CODE_LENGTH,
        pattern=NIST_CODE_PATTERN,
        description="NIST CSF 2.0 subcategory identifier.",
        examples=["ID.AM-01"],
    )

    status: CheckStatus = Field(
        strict=False,
        description="Individual compliance check outcome.",
        examples=["pass"],
    )

    details: str | None = Field(
        default=None,
        max_length=MAX_DETAILS_LENGTH,
        description="Optional scanner evidence or check details.",
        examples=["Instance recorded in asset inventory."],
    )

    @field_validator(
        "asset_external_id",
        "asset_name",
        "source_system",
        "nist_code",
    )
    @classmethod
    def validate_required_fields(
        cls,
        value: str,
    ) -> str:
        """Reject malformed required text fields."""

        return validate_required_text(value)

    @field_validator("asset_type", "status", mode="before")
    @classmethod
    def validate_enum_input(cls, value):
        """Prevent non-string values from being coerced into enums."""

        if not isinstance(value, str):
            raise ValueError(
                "Enum values must be strings."
            )

        return value

    @field_validator("nist_code")
    @classmethod
    def validate_nist_code(
        cls,
        value: str,
    ) -> str:
        """Require the complete NIST identifier structure."""

        if not NIST_CODE_REGEX.fullmatch(value):
            raise ValueError(
                "Invalid NIST subcategory code structure."
            )

        return value

    @field_validator("details")
    @classmethod
    def validate_details(
        cls,
        value: str | None,
    ) -> str | None:
        """Validate optional multiline scanner evidence."""

        if value is None:
            return None

        return validate_utf8_text(
            value,
            allow_multiline=True,
        )


# ==========================================================
# Complete scanner ingestion request
# ==========================================================


class IngestRequest(BaseModel):
    """Validate a complete incoming scanner payload."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    source: str = Field(
        min_length=1,
        max_length=MAX_SOURCE_LENGTH,
        description="Identifier of the reporting scanner.",
        examples=["aws_scanner"],
    )

    checks: list[RawCheckInput] = Field(
        min_length=1,
        max_length=MAX_CHECKS_PER_REQUEST,
        description="Compliance checks belonging to one scan.",
    )

    @field_validator("source")
    @classmethod
    def validate_source(
        cls,
        value: str,
    ) -> str:
        """Validate the reporting scanner identifier."""

        return validate_required_text(value)


# ==========================================================
# Successful ingestion response
# ==========================================================


class IngestResponse(BaseModel):
    """Represent a successfully persisted scanner payload."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    scan_id: int = Field(
        gt=0,
        description="Database-generated scan identifier.",
        examples=[1],
    )

    raw_check_count: int = Field(
        ge=1,
        le=MAX_CHECKS_PER_REQUEST,
        description="Number of successfully persisted checks.",
        examples=[3],
    )

    status: Literal["ingested"] = Field(
        description="Successful ingestion status.",
        examples=["ingested"],
    )

    maturity_tier: float | None = Field(
        default=None,
        ge=0.0,
        le=4.0,
        allow_inf_nan=False,
        description=(
            "Calculated overall maturity score for the scan."
        ),
        examples=[2.4],
    )


    risk_recalculated: bool = Field(
        default=False,
        description=(
            "Whether financial risk was recalculated "
            "for this scan."
        ),
    )

    annualized_loss_expectancy: float | None = Field(
        default=None,
        ge=0.0,
        allow_inf_nan=False,
        description=(
            "Synthetic annualized loss expectancy "
            "in USD, when recalculated."
        ),
    )

    value_at_risk: float | None = Field(
        default=None,
        ge=0.0,
        allow_inf_nan=False,
        description=(
            "Synthetic value at risk in USD, "
            "when recalculated."
        ),
    )

    @model_validator(mode="after")
    def validate_risk_consistency(self):
        """Ensure risk metrics agree with recalculation status."""

        if self.risk_recalculated:

            if (
                self.annualized_loss_expectancy is None
                or self.value_at_risk is None
            ):
                raise ValueError(
                    "Recalculated risk requires both metrics."
                )

        elif (
            self.annualized_loss_expectancy is not None
            or self.value_at_risk is not None
        ):
            raise ValueError(
                "Risk metrics require risk recalculation."
            )

        return self



# ==========================================================
# Day 5 - Dashboard response schemas
# ==========================================================


class PillarSummary(BaseModel):
    """Current compliance summary for one NIST function."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "function": "Protect",
                    "pass_count": 3,
                    "fail_count": 4,
                    "not_applicable_count": 0,
                    "error_count": 0,
                    "total": 7,
                    "pass_rate": 42.9,
                }
            ]
        },
    )

    function: str
    pass_count: int = Field(ge=0)
    fail_count: int = Field(ge=0)
    not_applicable_count: int = Field(ge=0)
    error_count: int = Field(ge=0)
    total: int = Field(ge=0)
    pass_rate: float = Field(ge=0, le=100)


class FindingOut(BaseModel):
    """Detailed current compliance finding."""

    model_config = ConfigDict(
        extra="forbid",
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "asset_name": "prod-web-01",
                    "asset_external_id": "i-mock-web-001",
                    "asset_type": "aws_ec2",
                    "nist_code": "PR.AA-01",
                    "nist_function": "Protect",
                    "status": "fail",
                    "details": "Access credentials are not centrally managed.",
                    "checked_at": "2026-12-26T10:00:00",
                }
            ]
        },
    )

    id: int
    asset_name: str
    asset_external_id: str
    asset_type: AssetType
    nist_code: str
    nist_function: str
    status: CheckStatus
    details: str | None
    checked_at: datetime


class FindingsPage(BaseModel):
    """Paginated collection of current compliance findings."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "total": 1,
                    "limit": 50,
                    "offset": 0,
                    "results": [
                        {
                            "id": 1,
                            "asset_name": "prod-web-01",
                            "asset_external_id": "i-mock-web-001",
                            "asset_type": "aws_ec2",
                            "nist_code": "PR.AA-01",
                            "nist_function": "Protect",
                            "status": "fail",
                            "details": "Access credentials are not centrally managed.",
                            "checked_at": "2026-12-26T10:00:00",
                        }
                    ],
                }
            ]
        },
    )

    total: int = Field(ge=0)
    limit: int = Field(ge=1, le=500)
    offset: int = Field(ge=0)
    results: list[FindingOut]


# ==========================================================
# Day 9 - Historical snapshot response schemas
# ==========================================================


class HistoryEntry(BaseModel):
    """Represent one historical compliance and risk snapshot."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    scan_id: int = Field(
        gt=0,
        description="Unique identifier of the historical scan.",
    )

    source: str = Field(
        min_length=1,
        description="Identifier of the reporting scanner.",
    )

    received_at: datetime = Field(
        description="UTC timestamp when the scan was received.",
    )

    raw_check_count: int = Field(
        ge=0,
        description="Number of compliance checks in the scan.",
    )

    maturity_tier: float | None = Field(
        default=None,
        ge=0.0,
        le=4.0,
        allow_inf_nan=False,
        description="Stored maturity score for this scan.",
    )

    annualized_loss_expectancy: float | None = Field(
        default=None,
        allow_inf_nan=False,
        description="Stored annualized loss expectancy, if available.",
    )

    value_at_risk: float | None = Field(
        default=None,
        allow_inf_nan=False,
        description="Stored value at risk, if available.",
    )


class HistoryResponse(BaseModel):
    """Paginated chronological collection of historical scans."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    total: int = Field(
        ge=0,
        description="Total scans matching the date filters.",
    )

    limit: int = Field(
        ge=1,
        le=1000,
        description="Maximum number of returned snapshots.",
    )

    offset: int = Field(
        ge=0,
        description="Number of matching snapshots skipped.",
    )

    results: list[HistoryEntry] = Field(
        description="Historical snapshots in chronological order.",
    )


# ==========================================================
# Day 10 - Configuration drift response schemas
# ==========================================================


DriftType = Literal[
    "newly_failed",
    "improved",
    "changed",
]


class DriftEvent(BaseModel):
    """Represent one configuration drift event."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    asset_id: int = Field(
        gt=0,
        description="Database identifier of the affected asset.",
    )

    asset_name: str = Field(
        min_length=1,
        max_length=MAX_ASSET_NAME_LENGTH,
        description="Human-readable affected asset name.",
    )

    nist_code: str = Field(
        min_length=1,
        max_length=MAX_NIST_CODE_LENGTH,
        pattern=NIST_CODE_PATTERN,
        description="Affected NIST CSF 2.0 subcategory.",
    )

    nist_function: str = Field(
        min_length=1,
        max_length=50,
        description="NIST CSF function of the affected control.",
    )

    previous_status: CheckStatus = Field(
        strict=False,
        description="Compliance status in the previous scan.",
    )

    current_status: CheckStatus = Field(
        strict=False,
        description="Compliance status in the current scan.",
    )

    drift_type: DriftType = Field(
        description="Classification of the status transition.",
    )

    @model_validator(mode="after")
    def validate_transition(self):
        """Ensure the drift classification matches the statuses."""

        if self.previous_status == self.current_status:
            raise ValueError(
                "Drift events require different statuses."
            )

        if (
            self.previous_status == CheckStatus.PASS
            and self.current_status == CheckStatus.FAIL
        ):
            expected = "newly_failed"

        elif (
            self.previous_status == CheckStatus.FAIL
            and self.current_status == CheckStatus.PASS
        ):
            expected = "improved"

        else:
            expected = "changed"

        if self.drift_type != expected:
            raise ValueError(
                "Drift classification does not match "
                "the status transition."
            )

        return self


class DriftResponse(BaseModel):
    """Represent configuration drift for one historical scan."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
    )

    scan_id: int = Field(
        gt=0,
        description="Identifier of the scan being evaluated.",
    )

    total_changes: int = Field(
        ge=0,
        description="Total number of detected status changes.",
    )

    newly_failed_count: int = Field(
        ge=0,
        description="Number of controls transitioning from pass to fail.",
    )

    events: list[DriftEvent] = Field(
        description="Detected configuration drift events.",
    )

    @model_validator(mode="after")
    def validate_event_counts(self):
        """Ensure event counts and identities are consistent."""

        if self.total_changes != len(self.events):
            raise ValueError(
                "Total changes must equal the number of events."
            )

        expected_newly_failed = sum(
            event.drift_type == "newly_failed"
            for event in self.events
        )

        if self.newly_failed_count != expected_newly_failed:
            raise ValueError(
                "Newly failed count does not match drift events."
            )

        identities = {
            (event.asset_id, event.nist_code)
            for event in self.events
        }

        if len(identities) != len(self.events):
            raise ValueError(
                "Duplicate asset and control drift events "
                "are not permitted."
            )

        return self


# ==========================================================
# Day 11 - Gap analysis response schema
# ==========================================================


GapFunction = Literal[
    "Govern",
    "Identify",
    "Protect",
    "Detect",
    "Respond",
    "Recover",
]


class GapEntry(BaseModel):
    """Current maturity gap for one NIST CSF 2.0 function."""

    model_config = ConfigDict(
        extra="forbid",
        strict=True,
        hide_input_in_errors=True,
        json_schema_extra={
            "examples": [
                {
                    "function": "Protect",
                    "current_tier": 2.0,
                    "target_tier": 4.0,
                    "gap": 2.0,
                    "checks_considered": 4,
                },
                {
                    "function": "Respond",
                    "current_tier": 4.0,
                    "target_tier": 3.5,
                    "gap": -0.5,
                    "checks_considered": 2,
                },
            ]
        },
    )

    function: GapFunction = Field(
        description="Supported NIST CSF 2.0 function.",
    )

    current_tier: float | None = Field(
        ge=0.0,
        le=4.0,
        allow_inf_nan=False,
        description=(
            "Current calculated maturity score, or null "
            "when no scoreable checks are available."
        ),
    )

    target_tier: float | None = Field(
        ge=1.0,
        le=4.0,
        allow_inf_nan=False,
        description=(
            "Average target tier across seeded subcategories, "
            "or null when no target profile exists."
        ),
    )

    gap: float | None = Field(
        ge=-3.0,
        le=4.0,
        allow_inf_nan=False,
        description=(
            "Target tier minus current tier, rounded to two "
            "decimal places. Null when maturity or target "
            "data is unavailable."
        ),
    )

    checks_considered: int = Field(
        ge=0,
        description=(
            "Number of latest pass and fail checks used "
            "in the maturity calculation."
        ),
    )

    @model_validator(mode="after")
    def validate_gap_consistency(self):
        """Ensure assessment counts and gap values agree."""

        if self.checks_considered == 0:

            if self.current_tier is not None:
                raise ValueError(
                    "Current maturity must be null when "
                    "no scoreable checks exist."
                )

            if self.gap is not None:
                raise ValueError(
                    "Gap must be null when no scoreable "
                    "checks exist."
                )

            return self

        if self.current_tier is None:
            raise ValueError(
                "Current maturity is required when "
                "scoreable checks exist."
            )

        if self.target_tier is None:
            raise ValueError(
                "Target maturity is required when "
                "scoreable checks exist."
            )

        if self.gap is None:
            raise ValueError(
                "Gap is required when current and target "
                "maturity are available."
            )

        expected_gap = round(
            self.target_tier - self.current_tier,
            2,
        )

        if self.gap != expected_gap:
            raise ValueError(
                "Gap must equal target maturity minus "
                "current maturity, rounded to two "
                "decimal places."
            )

        return self
