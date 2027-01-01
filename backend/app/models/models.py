
"""SQLAlchemy ORM models for the GovernX database."""

from datetime import datetime, timezone
from enum import Enum

from sqlalchemy import (
    Column,
    DateTime,
    Enum as SQLAlchemyEnum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


def utc_now() -> datetime:
    """Return a naive datetime representing UTC."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ==========================================================
# Enumerations
# ==========================================================


class AssetType(str, Enum):
    """Supported infrastructure and identity asset types."""

    AWS_EC2 = "aws_ec2"
    AWS_IAM_USER = "aws_iam_user"
    AWS_S3_BUCKET = "aws_s3_bucket"
    AD_USER = "ad_user"
    AD_POLICY = "ad_policy"
    ENDPOINT = "endpoint"
    OTHER = "other"


class CheckStatus(str, Enum):
    """Supported compliance check outcomes."""

    PASS = "pass"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"
    ERROR = "error"


# ==========================================================
# NIST CSF subcategories
# ==========================================================


class NISTSubcategory(Base):
    """Represent a NIST CSF compliance subcategory."""

    __tablename__ = "nist_subcategories"

    id = Column(
        Integer,
        primary_key=True,
    )

    code = Column(
        String(20),
        unique=True,
        index=True,
        nullable=False,
    )

    function = Column(
        String(50),
        nullable=False,
    )

    category = Column(
        String(100),
        nullable=False,
    )

    description = Column(
        Text,
        nullable=False,
    )

    target_tier = Column(
        Integer,
        default=3,
        nullable=False,
    )

    raw_checks = relationship(
        "RawCheck",
        back_populates="subcategory",
    )


# ==========================================================
# Discovered assets
# ==========================================================


class Asset(Base):
    """Represent a discovered infrastructure or identity asset."""

    __tablename__ = "assets"

    id = Column(
        Integer,
        primary_key=True,
    )

    external_id = Column(
        String(255),
        index=True,
        nullable=False,
    )

    name = Column(
        String(255),
        nullable=False,
    )

    asset_type = Column(
        SQLAlchemyEnum(
            AssetType,
            name="asset_type_enum",
            values_callable=lambda enum_class: [
                member.value for member in enum_class
            ],
            validate_strings=True,
            create_constraint=True,
            native_enum=False,
        ),
        nullable=False,
    )

    source_system = Column(
        String(100),
        nullable=False,
    )

    created_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

    raw_checks = relationship(
        "RawCheck",
        back_populates="asset",
    )


# ==========================================================
# Scan history
# ==========================================================


class ScanHistory(Base):
    """Represent a security scan received by GovernX."""

    __tablename__ = "scan_history"

    id = Column(
        Integer,
        primary_key=True,
    )

    source = Column(
        String(100),
        nullable=False,
    )

    received_at = Column(
        DateTime,
        default=utc_now,
        index=True,
        nullable=False,
    )

    raw_check_count = Column(
        Integer,
        default=0,
        nullable=False,
    )

    raw_checks = relationship(
        "RawCheck",
        back_populates="scan",
    )

    risk_metric = relationship(
        "RiskMetric",
        back_populates="scan",
        uselist=False,
    )


# ==========================================================
# Raw compliance checks
# ==========================================================


class RawCheck(Base):
    """Represent an individual compliance check result."""

    __tablename__ = "raw_checks"

    id = Column(
        Integer,
        primary_key=True,
    )

    asset_id = Column(
        Integer,
        ForeignKey("assets.id"),
        nullable=False,
    )

    subcategory_id = Column(
        Integer,
        ForeignKey("nist_subcategories.id"),
        nullable=False,
    )

    scan_id = Column(
        Integer,
        ForeignKey("scan_history.id"),
        nullable=False,
    )

    status = Column(
        SQLAlchemyEnum(
            CheckStatus,
            name="check_status_enum",
            values_callable=lambda enum_class: [
                member.value for member in enum_class
            ],
            validate_strings=True,
            create_constraint=True,
            native_enum=False,
        ),
        nullable=False,
    )

    details = Column(
        Text,
        nullable=True,
    )

    checked_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

    asset = relationship(
        "Asset",
        back_populates="raw_checks",
    )

    subcategory = relationship(
        "NISTSubcategory",
        back_populates="raw_checks",
    )

    scan = relationship(
        "ScanHistory",
        back_populates="raw_checks",
    )

    __table_args__ = (
        Index(
            "ix_raw_checks_latest",
            asset_id,
            subcategory_id,
            checked_at.desc(),
            id.desc(),
        ),
        Index(
            "ix_raw_checks_scan_latest",
            scan_id,
            asset_id,
            subcategory_id,
            checked_at.desc(),
            id.desc(),
        ),
    )


# ==========================================================
# Calculated risk metrics
# ==========================================================


class RiskMetric(Base):
    """Represent calculated maturity and financial risk metrics."""

    __tablename__ = "risk_metrics"

    id = Column(
        Integer,
        primary_key=True,
    )

    scan_id = Column(
        Integer,
        ForeignKey("scan_history.id"),
        unique=True,
        nullable=False,
    )

    overall_maturity_tier = Column(
        Float,
        nullable=True,
    )

    annualized_loss_expectancy = Column(
        Float,
        nullable=True,
    )

    value_at_risk = Column(
        Float,
        nullable=True,
    )

    computed_at = Column(
        DateTime,
        default=utc_now,
        nullable=False,
    )

    scan = relationship(
        "ScanHistory",
        back_populates="risk_metric",
    )
