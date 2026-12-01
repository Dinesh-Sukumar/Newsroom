"""directory import metadata and partner onboarding targets"""

from alembic import op
import sqlalchemy as sa


revision = "bf61d828c190"
down_revision = "46fe940b4953"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("sources", sa.Column("registry_category", sa.String(length=64), nullable=False, server_default="general"))
    op.add_column("sources", sa.Column("configured_method", sa.String(length=32), nullable=False, server_default="unverified"))
    op.add_column("sources", sa.Column("validation_status", sa.String(length=32), nullable=False, server_default="pending_network_review"))
    op.add_column("sources", sa.Column("directory_reference", sa.String(length=255), nullable=True))
    op.create_index("ix_sources_registry_category", "sources", ["registry_category"], unique=False)
    op.create_index("ix_sources_validation_status", "sources", ["validation_status"], unique=False)
    op.create_table(
        "partner_onboarding_targets",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("target_type", sa.String(length=64), nullable=False),
        sa.Column("requested_slots", sa.Integer(), nullable=False),
        sa.Column("coverage", sa.String(length=160), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("note", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("target_type"),
    )
    op.create_index("ix_partner_onboarding_targets_status", "partner_onboarding_targets", ["status"], unique=False)


def downgrade():
    op.drop_index("ix_partner_onboarding_targets_status", table_name="partner_onboarding_targets")
    op.drop_table("partner_onboarding_targets")
    op.drop_index("ix_sources_validation_status", table_name="sources")
    op.drop_index("ix_sources_registry_category", table_name="sources")
    op.drop_column("sources", "directory_reference")
    op.drop_column("sources", "validation_status")
    op.drop_column("sources", "configured_method")
    op.drop_column("sources", "registry_category")
