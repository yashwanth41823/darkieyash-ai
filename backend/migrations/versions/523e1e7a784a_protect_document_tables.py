"""protect document tables

Revision ID: 523e1e7a784a
Revises: 54a0b97a8e50
Create Date: 2026-12-29 10:57:28.241018

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '523e1e7a784a'
down_revision: Union[str, Sequence[str], None] = '54a0b97a8e50'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    tenant = "NULLIF(current_setting('app.current_organization_id', true), '')::uuid"
    for table in ("documents", "document_permissions"):
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} TO darkiey_app "
            f"USING (organization_id = {tenant}) "
            f"WITH CHECK (organization_id = {tenant})"
        )


def downgrade() -> None:
    for table in ("documents", "document_permissions"):
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")