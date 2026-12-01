"""Add source-registry fields from the SpandanaTV PDF catalogue."""

from alembic import op
import sqlalchemy as sa

revision = "d2a4f2b1c8aa"
down_revision = "c83d2f417a19"
branch_labels = None
depends_on = None


def upgrade():
    columns = [
        ("registry_source_id", sa.String(32)),
        ("registry_owner", sa.Text()),
        ("registry_beat", sa.Text()),
        ("registry_coverage", sa.Text()),
        ("collection_method", sa.Text()),
        ("recommended_frequency", sa.String(255)),
        ("permission_class", sa.String(16)),
        ("reliability_tier", sa.String(16)),
        ("editor_assignment", sa.Text()),
        ("intended_usage", sa.Text()),
        ("sensitivity_notes", sa.Text()),
    ]
    for name, column_type in columns:
        op.add_column("sources", sa.Column(name, column_type, nullable=True))
    op.create_unique_constraint("uq_sources_registry_source_id", "sources", ["registry_source_id"])
    op.create_index("ix_sources_permission_class", "sources", ["permission_class"])
    op.create_index("ix_sources_reliability_tier", "sources", ["reliability_tier"])


def downgrade():
    op.drop_index("ix_sources_reliability_tier", table_name="sources")
    op.drop_index("ix_sources_permission_class", table_name="sources")
    op.drop_constraint("uq_sources_registry_source_id", "sources", type_="unique")
    for name, _ in [
        ("sensitivity_notes", None), ("intended_usage", None), ("editor_assignment", None),
        ("reliability_tier", None), ("permission_class", None), ("recommended_frequency", None),
        ("collection_method", None), ("registry_coverage", None), ("registry_beat", None),
        ("registry_owner", None), ("registry_source_id", None),
    ]:
        op.drop_column("sources", name)
