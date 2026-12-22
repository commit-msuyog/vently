"""add profile links and preferences

Revision ID: b7d2e41c9a05
Revises: a3c91d7e5b42
Create Date: 2026-12-20 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7d2e41c9a05'
down_revision: Union[str, Sequence[str], None] = 'a3c91d7e5b42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('candidate_profiles', sa.Column('linkedin_url', sa.String(length=500), nullable=True))
    op.add_column('candidate_profiles', sa.Column('github_url', sa.String(length=500), nullable=True))
    op.add_column('candidate_profiles', sa.Column('portfolio_url', sa.String(length=500), nullable=True))
    op.add_column('candidate_profiles', sa.Column('graduation_year', sa.Integer(), nullable=True))
    op.add_column('candidate_profiles', sa.Column('desired_roles', sa.JSON(), server_default='[]', nullable=False))
    op.add_column('candidate_profiles', sa.Column('preferred_locations', sa.JSON(), server_default='[]', nullable=False))
    op.add_column('candidate_profiles', sa.Column('preferred_employment_types', sa.JSON(), server_default='[]', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('candidate_profiles', 'preferred_employment_types')
    op.drop_column('candidate_profiles', 'preferred_locations')
    op.drop_column('candidate_profiles', 'desired_roles')
    op.drop_column('candidate_profiles', 'graduation_year')
    op.drop_column('candidate_profiles', 'portfolio_url')
    op.drop_column('candidate_profiles', 'github_url')
    op.drop_column('candidate_profiles', 'linkedin_url')
