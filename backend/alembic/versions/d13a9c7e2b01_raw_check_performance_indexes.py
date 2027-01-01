"""Add composite raw check performance indexes."""

from alembic import op
import sqlalchemy as sa

revision = "d13a9c7e2b01"
down_revision = "85b52c72763d"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index(
        "ix_raw_checks_latest",
        "raw_checks",
        [
            "asset_id",
            "subcategory_id",
            sa.text("checked_at DESC"),
            sa.text("id DESC"),
        ],
        unique=False,
    )

    op.create_index(
        "ix_raw_checks_scan_latest",
        "raw_checks",
        [
            "scan_id",
            "asset_id",
            "subcategory_id",
            sa.text("checked_at DESC"),
            sa.text("id DESC"),
        ],
        unique=False,
    )


def downgrade():
    op.drop_index(
        "ix_raw_checks_scan_latest",
        table_name="raw_checks",
    )

    op.drop_index(
        "ix_raw_checks_latest",
        table_name="raw_checks",
    )
