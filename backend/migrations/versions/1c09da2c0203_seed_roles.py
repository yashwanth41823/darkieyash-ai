"""seed roles

Revision ID: 1c09da2c0203
Revises: c3e5283a30c4
Create Date: 2026-12-27 17:07:34.978296

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '1c09da2c0203'
down_revision: Union[str, Sequence[str], None] = 'c3e5283a30c4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute(
        "INSERT INTO roles (id, name) VALUES "
        "(1, 'super_admin'), (2, 'organization_admin'), "
        "(3, 'department_manager'), (4, 'employee')"
    )
    op.execute("REVOKE INSERT, UPDATE, DELETE ON roles FROM darkiey_app")


def downgrade() -> None:
    op.execute("GRANT INSERT, UPDATE, DELETE ON roles TO darkiey_app")
    op.execute("DELETE FROM roles WHERE id IN (1, 2, 3, 4)")