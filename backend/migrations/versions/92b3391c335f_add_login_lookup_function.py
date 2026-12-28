"""add login lookup function

Revision ID: 92b3391c335f
Revises: d0907b0651e4
Create Date: 2026-12-28 11:21:28.676198

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '92b3391c335f'
down_revision: Union[str, Sequence[str], None] = 'd0907b0651e4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

def upgrade() -> None:
    op.execute(
        """
        CREATE FUNCTION find_user_for_login(login_email text)
        RETURNS TABLE (
            user_id uuid,
            organization_id uuid,
            password_hash varchar,
            is_active boolean
        )
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = pg_catalog, public, pg_temp
        AS $$
            SELECT id, organization_id, password_hash, is_active
            FROM public.users
            WHERE email = login_email
        $$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION find_user_for_login(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION find_user_for_login(text) TO darkiey_app")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS find_user_for_login(text)")