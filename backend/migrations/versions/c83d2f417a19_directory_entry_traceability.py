"""Preserve every directory row even where channels share a URL."""

from alembic import op
import sqlalchemy as sa

revision = "c83d2f417a19"
down_revision = "bf61d828c190"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "source_directory_entries",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("directory_name", sa.String(255), nullable=False),
        sa.Column("entry_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("url", sa.Text(), nullable=False),
        sa.Column("category", sa.String(64), nullable=False),
        sa.Column("coverage", sa.String(160), nullable=False),
        sa.Column("source_id", sa.UUID(), sa.ForeignKey("sources.id", ondelete="SET NULL")),
        sa.Column("match_reason", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("directory_name", "entry_number", name="uq_directory_entry"),
    )


def downgrade():
    op.drop_table("source_directory_entries")
