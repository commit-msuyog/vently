"""add application task status

Revision ID: a3c91d7e5b42
Revises: f5a43d563ad4
Create Date: 2026-12-19 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c91d7e5b42'
down_revision: Union[str, Sequence[str], None] = 'f5a43d563ad4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('applications', sa.Column('preparation_status', sa.String(length=50), server_default='not_started', nullable=False))
    op.add_column('applications', sa.Column('preparation_error', sa.Text(), nullable=True))
    op.add_column('applications', sa.Column('fill_status', sa.String(length=50), server_default='not_started', nullable=False))
    op.add_column('applications', sa.Column('fill_error', sa.Text(), nullable=True))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('applications', 'fill_error')
    op.drop_column('applications', 'fill_status')
    op.drop_column('applications', 'preparation_error')
    op.drop_column('applications', 'preparation_status')
