"""enable row level security

Revision ID: d0907b0651e4
Revises: 1c09da2c0203
Create Date: 2026-12-28 01:27:53.257192

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd0907b0651e4'
down_revision: Union[str, Sequence[str], None] = '1c09da2c0203'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TENANT = "NULLIF(current_setting('app.current_organization_id', true), '')::uuid"

TABLES = {
    "organizations": "id",
    "departments": "organization_id",
    "users": "organization_id",
}


def upgrade() -> None:
    for table, column in TABLES.items():
        op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
        op.execute(
            f"CREATE POLICY tenant_isolation ON {table} TO darkiey_app "
            f"USING ({column} = {TENANT}) "
            f"WITH CHECK ({column} = {TENANT})"
        )


def downgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP POLICY tenant_isolation ON {table}")
        op.execute(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY")