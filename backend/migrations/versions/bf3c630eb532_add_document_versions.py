"""add document versions

Revision ID: bf3c630eb532
Revises: bb56922b3aa8
Create Date: 2026-12-30 13:27:30.810218

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'bf3c630eb532'
down_revision: Union[str, Sequence[str], None] = 'bb56922b3aa8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.add_column("documents", sa.Column("family_id", sa.Uuid(), nullable=True))
    op.add_column(
        "documents",
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
    )
    op.add_column(
        "documents",
        sa.Column(
            "is_latest", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
    )
    # Existing documents are each the first version of their own family.
    op.execute("UPDATE documents SET family_id = id")
    op.alter_column("documents", "family_id", nullable=False)
    op.create_unique_constraint(
        "uq_documents_family_id_version", "documents", ["family_id", "version"]
    )
    op.create_index(
        "uq_documents_latest_family",
        "documents",
        ["family_id"],
        unique=True,
        postgresql_where=sa.text("is_latest"),
    )


def downgrade() -> None:
    op.drop_index("uq_documents_latest_family", table_name="documents")
    op.drop_constraint("uq_documents_family_id_version", "documents")
    op.drop_column("documents", "is_latest")
    op.drop_column("documents", "version")
    op.drop_column("documents", "family_id")