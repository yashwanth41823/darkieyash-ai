"""protect document chunks

Revision ID: e0ebb4f0e196
Revises: fa1ed8fef32f
Create Date: 2026-12-29 16:03:52.900861

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e0ebb4f0e196'
down_revision: Union[str, Sequence[str], None] = 'fa1ed8fef32f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
